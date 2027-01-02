/* Soul's core: a thin layer over wlroots. It moves input and frames; every decision
 * (place, focus, keys, drags) is asked of Python through one callback. */
#define WLR_USE_UNSTABLE
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/ioctl.h>
#ifdef __linux__
#include <sys/prctl.h>
#endif
#include <time.h>
#include <unistd.h>
#include <wayland-client.h>
#include <wayland-server-core.h>
#include <wlr/backend.h>
#include <wlr/backend/multi.h>
#include <wlr/config.h>
#include <wlr/render/color.h>
#include <wlr/render/pixman.h>
#include <wlr/render/swapchain.h>
#if WLR_HAS_SESSION       /* the package leaves the real screen out */
#include <wlr/backend/session.h>
#endif
#include <wlr/backend/wayland.h>
#include <wlr/backend/headless.h>
#include <wlr/interfaces/wlr_buffer.h>
#include <wlr/interfaces/wlr_keyboard.h>
#include <wlr/render/allocator.h>
#include <wlr/render/pixman.h>
#include <wlr/render/wlr_renderer.h>
#include <wlr/types/wlr_compositor.h>
#include <wlr/types/wlr_cursor.h>
#include <wlr/types/wlr_data_control_v1.h>
#include <wlr/types/wlr_data_device.h>
#include <wlr/types/wlr_ext_data_control_v1.h>
#include <wlr/types/wlr_ext_image_capture_source_v1.h>
#include <wlr/types/wlr_ext_image_copy_capture_v1.h>
#include <wlr/types/wlr_input_method_v2.h>
#include <wlr/types/wlr_keyboard.h>
#include <wlr/types/wlr_keyboard_shortcuts_inhibit_v1.h>
#include <wlr/types/wlr_layer_shell_v1.h>
#include <wlr/types/wlr_output.h>
#include <wlr/types/wlr_output_layout.h>
#include <wlr/types/wlr_output_management_v1.h>
#include <wlr/types/wlr_pointer.h>
#include <wlr/types/wlr_primary_selection.h>
#include <wlr/types/wlr_primary_selection_v1.h>
#include <wlr/types/wlr_scene.h>
#include <wlr/types/wlr_screencopy_v1.h>
#include <wlr/types/wlr_seat.h>
#include <wlr/types/wlr_server_decoration.h>
#include <wlr/types/wlr_subcompositor.h>
#include <wlr/types/wlr_text_input_v3.h>
#include <wlr/types/wlr_viewporter.h>
#include <wlr/types/wlr_virtual_keyboard_v1.h>
#include <wlr/types/wlr_virtual_pointer_v1.h>
#include <wlr/types/wlr_xcursor_manager.h>
#include <wlr/types/wlr_xdg_decoration_v1.h>
#include <wlr/types/wlr_xdg_output_v1.h>
#include <wlr/types/wlr_xdg_shell.h>
#include <wlr/util/log.h>
#include <wlr/xwayland.h>
#include <xkbcommon/xkbcommon.h>
#include "gtk-shell-protocol.h"
#include "keyboard-shortcuts-inhibit-client-protocol.h"
#include "xdg-shell-client-protocol.h"

/* event name, window id (0 = none), four numbers, a text; the answer matters for key and button */
typedef int (*soul_cb)(const char *event, int id, int a, int b, int c, int d, const char *text);

#define LISTEN(signal, listener, fn) \
	do { (listener).notify = fn; wl_signal_add(signal, &(listener)); } while (0)

/* a full screen window covers the dock; the overview's pictures stand in for the windows; the lock for everything */
enum { BACKGROUND, BOTTOM, WINDOWS, TOP, FULL, OVERVIEW, OVERLAY, LOCK, TREES };

/* a Wayland window has a top, an X11 one has an x; bar: the title bar that Soul draws, for all that leave it to us */
struct window {
	int id;
	struct wl_list link;
	struct wlr_xdg_toplevel *top;
	struct wlr_xwayland_surface *x;
	struct wlr_scene_tree *tree;     /* an X11 window: only while it is shown */
	struct wlr_scene_tree *body, *bar;
	struct wlr_buffer *words;        /* its title as Python drew it: for the active bar, below that for the others */
	int drawn;                       /* the width its bar was drawn for */
	bool maximized, fullscreen;
	int commits;                     /* how often it had something new to show */
	int owed;                        /* how often it may still draw while hidden, to follow a new size */
	struct wl_listener map, unmap, commit, destroy, move, resize, maximize, minimize, fullscreened, title;
	struct wl_listener associate, dissociate, configure, geometry;
};
struct layer {
	struct wl_list link;
	struct wlr_layer_surface_v1 *surface;
	struct wlr_scene_layer_surface_v1 *scene;
	struct wl_listener map, unmap, commit, destroy, popup;
};
struct client { struct wl_listener made, gone; bool asked; };       /* a program, see client_made */
/* a program that asked who draws its title bar */
struct decoration { struct wlr_xdg_toplevel_decoration_v1 *xdg; struct wlr_server_decoration *kde; struct wl_listener mode, destroy; };
struct popup { struct wlr_xdg_popup *popup; struct wl_listener commit, reposition, destroy; };
struct output { struct wlr_output *out; struct wlr_scene_buffer *sign; struct wl_listener frame, state, destroy, commit;
	bool whole; struct wlr_swapchain *warm; struct { struct wlr_buffer *buffer; pixman_region32_t old; } kept[4]; };
struct keyboard { struct wlr_keyboard *kb; struct wl_client *from; struct wl_listener key, mods, destroy; };   /* from: a program's */
struct list { struct wlr_input_popup_surface_v2 *popup; struct wlr_scene_tree *tree; struct wl_list link; struct wl_listener map, unmap, destroy; };
struct text { struct wlr_text_input_v3 *in; struct wl_list link; struct wl_listener enable, commit, disable, destroy; };

static struct {
	soul_cb cb;
	struct wl_display *display;
	struct wl_event_loop *loop;
	struct wlr_backend *backend;
	struct wlr_session *session;     /* the real screen and keyboard, lent by the login system; else NULL */
	struct wlr_renderer *renderer;
	struct wlr_allocator *allocator;
	struct wlr_scene *scene;
	bool warm;                       /* night vision */
	struct wlr_scene_output_layout *scene_layout;
	struct wlr_scene_tree *trees[TREES];
	struct wlr_scene_tree *dragged;  /* at the pointer: the picture of what a program drags, in none of the trees */
	struct wl_listener ask_drag, drag_start;
	struct wlr_scene_tree *signs;    /* above all trees and in none of them: nothing covers it, clicks go through */
	struct wlr_buffer *sign;         /* as Python drew it, while something records */
	struct wlr_output_layout *layout;
	struct wlr_seat *seat;
	struct wlr_keyboard plain;       /* what the seat has while no other keyboard is there, see key_destroy */
	struct wlr_cursor *cursor;
	struct wlr_xcursor_manager *xcursor;
	struct wlr_xwayland *xwayland;   /* NULL: no X11 programs here */
	struct wl_listener new_x11, x11_ready;
	struct wl_list windows, layers;
	struct window *focused;
	int next_id, grab;
	bool overview, locked;
	struct wlr_xdg_decoration_manager_v1 *decorations;
	struct wlr_server_decoration_manager *kde_decorations;      /* GTK programs know only this older one */
	struct wl_listener new_decoration, new_kde_decoration, new_client;
	struct wlr_buffer *buttons;      /* the three buttons as Python drew them: active, not active, under the pointer */
	int hot, hot_button;     /* the window with the pointer on a button of its bar, and which one from the left */
	bool follow;             /* tell Python of each motion */
	bool tap;                /* the Super key went down, and nothing else since */
	struct wlr_keyboard_shortcuts_inhibit_manager_v1 *inhibit;
	double from_x, from_y;   /* where the surface under the pointer began when it was entered */
	struct wl_listener layout_change, new_output, new_input, new_top, new_popup, new_layer, new_vkbd, new_vptr, new_inhibitor;
	struct wlr_output_manager_v1 *outputs;
	struct wlr_screencopy_manager_v1 *screencopy;
	struct wl_list captures;         /* struct capture: the open sessions of the newer protocol */
	struct wl_listener new_capture;
	struct wl_listener outputs_apply, outputs_test;
	struct wl_listener motion, motion_abs, button, axis, frame, set_cursor, set_selection, set_primary;
	/* what writes Chinese, Japanese, Korean: an engine (IBus) between the keyboard and a program's text field */
	struct wlr_input_method_v2 *engine;
	struct wl_list texts;            /* struct text: the programs that can take its words */
	struct wl_list lists;            /* struct list: the words to choose from */
	struct wlr_scene_tree *over;     /* where they are shown: like the picture of a drag in none of the trees, so no click finds them */
	struct text *writing;            /* the field that has the keyboard, while the engine is on for it */
	uint8_t engines[96];             /* a bit for each key that went down for the engine: it hears of its end too */
	int writes;                      /* a language is chosen; with letters the engine rests, and no key goes there */
	int silent;                      /* keys in a row that it did nothing with, */
	uint32_t silent_since;           /* the first of them */
	int unread;                      /* how often in a row the engine had not read what it got */
	struct wl_event_source *engine_clock;
	struct wl_listener new_text, new_engine, engine_commit, engine_grab, engine_free, engine_gone, engine_list, focus_change;
} S;

/* Soul's own window on another desktop, see host_start */
static struct {
	struct wl_display *display;
	struct wl_compositor *compositor;
	struct xdg_wm_base *shell;
	struct wl_seat *seat;
	struct wl_pointer *pointer;
	struct wl_surface *surface;
	struct xdg_surface *xdg;
	struct xdg_toplevel *top;
	struct wlr_output *out;
	struct zwp_keyboard_shortcuts_inhibit_manager_v1 *inhibit;
	struct zwp_keyboard_shortcuts_inhibitor_v1 *inhibitor;      /* while we want all keys */
	uint32_t serial;                    /* of the last press: the desktop outside wants it for a move */
	int width, height, normal_w, normal_h;
	bool maximized, fullscreen, configured;
} H;

static uint32_t now_ms(void) {
	struct timespec t;
	clock_gettime(CLOCK_MONOTONIC, &t);
	return t.tv_sec * 1000 + t.tv_nsec / 1000000;
}
static struct window *find(int id) {
	struct window *w;
	wl_list_for_each(w, &S.windows, link) if (w->id == id && w->tree) return w;
	return NULL;
}
enum { BAR = 28, BUTTONS = 68 };        /* the height of a title bar, and the width of its buttons at the left */
static int bar_of(struct window *w) { return w->bar && !w->fullscreen ? BAR : 0; }
/* The size a program gave its window, cut to what it shows. wlroots cuts it only when the program names a size: one that
 * was hidden may name it before it draws it, and then kept its old size for ever. */
static struct wlr_box win_size(struct window *w) {
	struct wlr_box named = w->top->base->current.geometry, shown;
	if (wlr_box_empty(&named)) return w->top->base->geometry;
	wlr_surface_get_extents(w->top->base->surface, &shown);
	return wlr_box_intersection(&shown, &shown, &named) ? shown : named;
}
static int win_width(struct window *w) { return w->x ? w->x->width : win_size(w).width; }
static int win_height(struct window *w) { return (w->x ? w->x->height : win_size(w).height) + bar_of(w); }
static struct wlr_surface *win_surface(struct window *w) { return w->x ? w->x->surface : w->top->base->surface; }

/* a picture that Python drew, 4 bytes a pixel as cairo has them; it lives while something shows it */
struct picture { struct wlr_buffer base; uint32_t pixels[]; };
static void picture_destroy(struct wlr_buffer *b) { wlr_buffer_finish(b); free(wl_container_of(b, (struct picture *)0, base)); }
static bool picture_read(struct wlr_buffer *b, uint32_t flags, void **data, uint32_t *format, size_t *stride) {
	if (flags & WLR_BUFFER_DATA_PTR_ACCESS_WRITE) return false;
	*data = ((struct picture *)wl_container_of(b, (struct picture *)0, base))->pixels;
	*format = 0x34325241;           /* DRM_FORMAT_ARGB8888 */
	*stride = b->width * 4;
	return true;
}
static void picture_done(struct wlr_buffer *b) {}
static struct wlr_buffer *picture(const void *pixels, int width, int height) {
	static const struct wlr_buffer_impl impl = {
		.destroy = picture_destroy, .begin_data_ptr_access = picture_read, .end_data_ptr_access = picture_done };
	struct picture *p = calloc(1, sizeof(*p) + (size_t)width * height * 4);
	memcpy(p->pixels, pixels, (size_t)width * height * 4);
	wlr_buffer_init(&p->base, &impl, width, height);
	return &p->base;
}
static void keep_picture(struct wlr_buffer **place, struct wlr_buffer *new) {
	if (*place) wlr_buffer_drop(*place);
	*place = new;
}
static void bar_rect(struct window *w, int x, int y, int width, int height, const float *color) {
	wlr_scene_node_set_position(&wlr_scene_rect_create(w->bar, width, height, color)->node, x, y);
}
/* one row of a picture, as much of it as there is room for */
static void bar_picture(struct window *w, struct wlr_buffer *b, int row, int x, int width) {
	if (!b || width <= 0) return;
	struct wlr_scene_buffer *n = wlr_scene_buffer_create(w->bar, b);
	if (!n) return;
	struct wlr_fbox part = { 0, row * BAR, width, BAR };
	wlr_scene_buffer_set_source_box(n, &part);
	wlr_scene_buffer_set_dest_size(n, width, BAR);
	wlr_scene_node_set_position(&n->node, x, 0);
}
/* the active title bar, the others, the line below, the words on the active one and on the others, the light edge */
static float C[6][4] = { { 0.80, 0.80, 0.83, 1 }, { 0.62, 0.62, 0.66, 1 }, { 0.40, 0.40, 0.45, 1 },
	{ 0.13, 0.13, 0.15, 1 }, { 0.13, 0.13, 0.15, 1 }, { 0.80, 0.80, 0.83, 1 } };
static void bar_draw(struct window *w) {
	if (!w->bar) return;
	bool active = S.focused == w;
	struct wlr_scene_node *n, *next;
	wl_list_for_each_safe(n, next, &w->bar->children, link) wlr_scene_node_destroy(n);
	int width = w->drawn = win_width(w), room = width - BUTTONS - 8;
	bar_rect(w, 0, 0, width, BAR, C[active ? 0 : 1]);
	if (active) bar_rect(w, 0, 0, width, 1, C[5]);
	bar_rect(w, 0, BAR - 1, width, 1, C[2]);
	bar_picture(w, S.buttons, S.hot == w->id ? 2 : active ? 0 : 1, 0, width < BUTTONS ? width : BUTTONS);
	if (w->words) {         /* in the middle of the bar, or of what the buttons leave */
		int words = w->words->width < room ? w->words->width : room, x = (width - words) / 2;
		bar_picture(w, w->words, active ? 0 : 1, x > BUTTONS ? x : BUTTONS, words);
	}
	wlr_scene_node_set_enabled(&w->bar->node, !w->fullscreen);
	wlr_scene_node_set_position(&w->body->node, 0, bar_of(w));
}
static void bar_set(struct window *w, bool on) {
	if (on == (w->bar != NULL)) return;
	if (on) w->bar = wlr_scene_tree_create(w->tree);
	else {
		wlr_scene_node_destroy(&w->bar->node);
		w->bar = NULL;
		wlr_scene_node_set_position(&w->body->node, 0, 0);
	}
	bar_draw(w);
}
/* the button under the pointer, from the left 1 to 3, or 0 */
static int bar_button(struct window *w) {
	int x = S.cursor->x - w->tree->node.x;
	return w->bar && x >= 4 && x < 64 ? 1 + (x - 4) / 20 : 0;
}
static void set_hot(struct window *w, int button) {
	int id = button ? w->id : 0;
	if (id == S.hot && button == S.hot_button) return;
	struct window *was = find(S.hot);
	S.hot = id;
	S.hot_button = button;
	if (was) bar_draw(was);
	if (button) bar_draw(w);
	S.cb("hover", id, button, 0, 0, 0, NULL);
}
/* X11 programs want to know where on the screen they are */
static void x_place(struct window *w, int width, int height) {
	wlr_xwayland_surface_configure(w->x, w->tree->node.x, w->tree->node.y + bar_of(w),
		width > 1 ? width : 1, height > 1 ? height : 1);
	bar_draw(w);
}
static void activate(struct window *w, bool on) {
	bar_draw(w);
	if (!w->x) { wlr_xdg_toplevel_set_activated(w->top, on); return; }
	wlr_xwayland_surface_activate(w->x, on);
	if (on) wlr_xwayland_surface_restack(w->x, NULL, XCB_STACK_MODE_ABOVE);
}

/* ---- outputs and layers (dock, backdrop) ---- */
static char main_name[64];
/* the one chosen, else the first */
static struct wlr_output *main_output(void) {
	struct wlr_output_layout_output *lo, *first = NULL;
	wl_list_for_each(lo, &S.layout->outputs, link) {
		if (!strcmp(lo->output->name, main_name)) return lo->output;
		if (!first) first = lo;
	}
	return first ? first->output : NULL;
}
static struct wlr_box usable;    /* of the main monitor: without the bar and the dock */
/* The sign that something records: in the upper right corner of every monitor, on the main one over its place in the bar. */
static void place_signs(void) {
	struct wlr_output *first = main_output();
	struct wlr_output_layout_output *lo;
	wl_list_for_each(lo, &S.layout->outputs, link) {
		struct output *o = lo->output->data;
		if (!o) continue;
		struct wlr_box box;
		wlr_output_layout_get_box(S.layout, lo->output, &box);
		int bar = lo->output == first ? usable.y - box.y : 0;
		if (!o->sign) o->sign = wlr_scene_buffer_create(S.signs, S.sign);
		if (o->sign) wlr_scene_node_set_position(&o->sign->node, box.x + box.width - 24, box.y + (bar > BAR ? bar - BAR : 0) + 6);
	}
}
static void layout_changed(struct wl_listener *li, void *data) { place_signs(); }
/* The bar, the dock and the rest of Soul are on the main monitor; the backdrop is behind all of them. */
static void arrange(void) {
	struct wlr_box all, full, use;
	wlr_output_layout_get_box(S.layout, NULL, &all);
	if (wlr_box_empty(&all)) return;
	wlr_output_layout_get_box(S.layout, main_output(), &full);
	use = full;
	struct layer *l;
	for (int exclusive = 1; exclusive >= 0; exclusive--)
		wl_list_for_each(l, &S.layers, link)
			if (l->surface->initialized && (l->surface->current.exclusive_zone > 0) == exclusive)
				wlr_scene_layer_surface_v1_configure(l->scene,
					l->surface->current.layer == ZWLR_LAYER_SHELL_V1_LAYER_BACKGROUND ? &all : &full, &use);
	usable = use;
	place_signs();
	S.cb("screen", 0, full.x, full.y, full.width, full.height, NULL);
	S.cb("usable", 0, use.x, use.y, use.width, use.height, NULL);
}
/* ---- who takes pictures of the screen ----
 * A recorder of the older protocol asks for each picture anew, one of the newer keeps a session open. */
struct capture { struct wl_list link; struct wl_client *client; struct wl_listener destroy; };
enum { WATCHERS = 256 };        /* many: each single picture has a place here for 3 s, and must not keep a recorder out */
static struct { pid_t pid; int64_t since, last; } watchers[WATCHERS];
static int64_t monotonic(void) {
	struct timespec t;
	clock_gettime(CLOCK_MONOTONIC, &t);
	return t.tv_sec * 1000LL + t.tv_nsec / 1000000;
}
static void takes_pictures(struct wl_client *client) {
	pid_t pid = 0;
	int64_t now = monotonic();
	int free = -1;
	wl_client_get_credentials(client, &pid, NULL, NULL);
	for (int i = 0; i < WATCHERS; i++) {
		bool gone = now - watchers[i].last > 3000;
		if (watchers[i].pid == pid && !gone) { watchers[i].last = now; return; }
		if (gone) free = i;
	}
	if (free < 0) return;
	watchers[free].pid = pid;
	watchers[free].since = watchers[free].last = now;
}
static void look_who(void) {
	struct wlr_screencopy_frame_v1 *f;
	wl_list_for_each(f, &S.screencopy->frames, link) if (f->resource) takes_pictures(wl_resource_get_client(f->resource));
	struct capture *c;
	wl_list_for_each(c, &S.captures, link) takes_pictures(c->client);
}
static void capture_destroy(struct wl_listener *li, void *data) {
	struct capture *c = wl_container_of(li, c, destroy);
	wl_list_remove(&c->link);
	wl_list_remove(&c->destroy.link);
	free(c);
}
static void new_capture(struct wl_listener *li, void *data) {
	struct wlr_ext_image_copy_capture_session_v1 *session = data;
	struct capture *c = calloc(1, sizeof(*c));
	c->client = wl_resource_get_client(session->resource);
	LISTEN(&session->events.destroy, c->destroy, capture_destroy);
	wl_list_insert(&S.captures, &c->link);
}
/* the processes that go on taking pictures; one picture is no watching */
int soul_watchers(int *pids, int max) {
	int count = 0;
	int64_t now = monotonic();
	look_who();
	for (int i = 0; i < WATCHERS && count < max; i++)
		if (now - watchers[i].last <= 3000 && watchers[i].last - watchers[i].since >= 1000) pids[count++] = watchers[i].pid;
	return count;
}

/* What the inspector shows; counted always, it costs nothing next to a drawn picture. */
static struct {
	long long frames, slow, pixels, ns;     /* since the start; slow: longer than the screen shows one picture */
	long long worst[2];                     /* of this second and of the one before */
	time_t second;
} N;
static void next_second(time_t now) {
	if (now == N.second) return;
	N.worst[1] = now == N.second + 1 ? N.worst[0] : 0;
	N.worst[0] = 0;
	N.second = now;
}
static void output_commit(struct wl_listener *li, void *data) {
	struct wlr_output_event_commit *e = data;
	if (!(e->state->committed & WLR_OUTPUT_STATE_BUFFER)) return;
	look_who();
	N.frames++;
	if (!(e->state->committed & WLR_OUTPUT_STATE_DAMAGE)) { N.pixels += (long long)e->output->width * e->output->height; return; }
	int count;
	const pixman_box32_t *r = pixman_region32_rectangles(&e->state->damage, &count);
	for (int i = 0; i < count; i++) N.pixels += (long long)(r[i].x2 - r[i].x1) * (r[i].y2 - r[i].y1);
}
static void place_lists(void);
/* ---- night vision: less blue and green, which keep people awake ----
 * A graphics card does it on the way to the screen. Without one, as on a remote desktop, each changed pixel is copied
 * into a buffer of ours. The scene's own buffers stay as they are, because it draws only what changed in them too. */
static const int WARM[3] = { 256, 192, 128 };        /* red, green, blue, of 256 */
static void warm_forget(struct output *o) {
	for (int i = 0; i < 4; i++) if (o->kept[i].buffer) pixman_region32_fini(&o->kept[i].old);
	memset(o->kept, 0, sizeof(o->kept));
	wlr_swapchain_destroy(o->warm);
	o->warm = NULL;
}
static void warm_rows(uint32_t *to, const uint32_t *from, int n) {
	for (int i = 0; i < n; i++) {
		uint32_t p = from[i];
		to[i] = (p & 0xFF000000) | ((p >> 16 & 255) * WARM[0] >> 8) << 16 | ((p >> 8 & 255) * WARM[1] >> 8) << 8 |
			(p & 255) * WARM[2] >> 8;
	}
}
static void warm_copy(struct output *o, struct wlr_output_state *st) {
	int w = st->buffer->width, h = st->buffer->height;
	if (!o->out->swapchain) return;
	if (o->warm && (o->warm->width != w || o->warm->height != h)) warm_forget(o);
	if (!o->warm) o->warm = wlr_swapchain_create(S.allocator, w, h, &o->out->swapchain->format);
	struct wlr_buffer *mine = o->warm ? wlr_swapchain_acquire(o->warm) : NULL;
	if (!mine) return;
	int at = -1;
	for (int i = 0; i < 4; i++) {        /* what changed now is old in each of ours */
		if (o->kept[i].buffer) pixman_region32_union(&o->kept[i].old, &o->kept[i].old, &st->damage);
		if (o->kept[i].buffer == mine) at = i;
	}
	for (int i = 0; i < 4 && at < 0; i++) if (!o->kept[i].buffer) {
		o->kept[at = i].buffer = mine;
		pixman_region32_init_rect(&o->kept[i].old, 0, 0, w, h);
	}
	void *from, *to;
	uint32_t format, format2;
	size_t step, step2;
	if (at >= 0 && wlr_buffer_begin_data_ptr_access(st->buffer, WLR_BUFFER_DATA_PTR_ACCESS_READ, &from, &format, &step)) {
		if (wlr_buffer_begin_data_ptr_access(mine, WLR_BUFFER_DATA_PTR_ACCESS_WRITE, &to, &format2, &step2)) {
			pixman_region32_intersect_rect(&o->kept[at].old, &o->kept[at].old, 0, 0, w, h);
			int count;
			const pixman_box32_t *r = pixman_region32_rectangles(&o->kept[at].old, &count);
			for (int i = 0; i < count; i++) for (int y = r[i].y1; y < r[i].y2; y++)
				warm_rows((uint32_t *)((char *)to + y * step2) + r[i].x1,
					(const uint32_t *)((const char *)from + y * step) + r[i].x1, r[i].x2 - r[i].x1);
			pixman_region32_clear(&o->kept[at].old);
			wlr_buffer_end_data_ptr_access(mine);
			wlr_buffer_end_data_ptr_access(st->buffer);
			wlr_output_state_set_buffer(st, mine);
		} else wlr_buffer_end_data_ptr_access(st->buffer);
	}
	wlr_buffer_unlock(mine);
}
static void warm_card(struct wlr_output_state *st) {
	struct wlr_color_transform *curves = NULL;
	if (S.warm) {
		static uint16_t c[3][256];
		for (int k = 0; k < 3; k++) for (int i = 0; i < 256; i++) c[k][i] = i * 257 * WARM[k] / 256;
		curves = wlr_color_transform_init_lut_3x1d(256, c[0], c[1], c[2]);
	}
	wlr_output_state_set_color_transform(st, curves);
	if (curves) wlr_color_transform_unref(curves);
}
static void draw(struct output *o, struct wlr_scene_output *so) {
	bool copies = wlr_renderer_is_pixman(S.renderer);
	if (!o->whole && !(S.warm && copies)) { wlr_scene_output_commit(so, NULL); return; }
	if (!o->whole && !wlr_scene_output_needs_frame(so)) return;
	struct wlr_output_state st;
	wlr_output_state_init(&st);
	if (wlr_scene_output_build_state(so, &st, NULL)) {
		if (o->whole) {
			pixman_region32_t all;
			pixman_region32_init_rect(&all, 0, 0, o->out->width, o->out->height);
			wlr_output_state_set_damage(&st, &all);
			pixman_region32_fini(&all);
			if (!copies) warm_card(&st);
		}
		if (S.warm && copies && st.committed & WLR_OUTPUT_STATE_BUFFER) warm_copy(o, &st);
		if (wlr_output_commit_state(o->out, &st)) o->whole = false;
		else if (o->whole && !copies) {         /* this card cannot */
			wlr_log(WLR_ERROR, "night vision: the graphics card cannot do it");
			o->whole = false;
			wlr_scene_output_commit(so, NULL);
		}
	}
	wlr_output_state_finish(&st);
	if (!S.warm && o->warm) warm_forget(o);
}
void soul_warm(int on) {
	S.warm = on;
	struct wlr_scene_output *so;
	wl_list_for_each(so, &S.scene->outputs, link) {
		struct output *o = so->output->data;
		if (!o) continue;
		o->whole = true;
		wlr_output_update_needs_frame(so->output);
	}
}
static void output_frame(struct wl_listener *li, void *data) {
	struct output *o = wl_container_of(li, o, frame);
	struct wlr_scene_output *so = wlr_scene_get_scene_output(S.scene, o->out);
	struct timespec from, t;
	long long before = N.frames;
	clock_gettime(CLOCK_MONOTONIC, &from);
	place_lists();
	draw(o, so);
	clock_gettime(CLOCK_MONOTONIC, &t);
	if (N.frames != before) {
		long long ns = (t.tv_sec - from.tv_sec) * 1000000000LL + t.tv_nsec - from.tv_nsec;
		next_second(t.tv_sec);
		N.ns += ns;
		if (ns > N.worst[0]) N.worst[0] = ns;
		if (o->out->refresh > 0 && ns > 1000000000000LL / o->out->refresh) N.slow++;
	}
	wlr_scene_output_send_frame_done(so, &t);
}
/* A nested or headless screen reports 0 Hz, and GTK 4 divides by it: say 60 Hz. */
static void fix_refresh(struct wlr_output *out) {
	if (out->refresh > 0) return;
	out->refresh = 60000;
	struct wl_resource *r;
	wl_resource_for_each(r, &out->resources) {
		wl_output_send_mode(r, WL_OUTPUT_MODE_CURRENT, out->width, out->height, out->refresh);
		if (wl_resource_get_version(r) >= WL_OUTPUT_DONE_SINCE_VERSION) wl_output_send_done(r);
	}
}
/* tell the clients that manage screens (the remote desktop server) what there is */
static void tell_outputs(void) {
	struct wlr_output_configuration_v1 *config = wlr_output_configuration_v1_create();
	struct wlr_output_layout_output *lo;
	wl_list_for_each(lo, &S.layout->outputs, link) {
		struct wlr_output_configuration_head_v1 *head =
			wlr_output_configuration_head_v1_create(config, lo->output);
		head->state.x = lo->x;
		head->state.y = lo->y;
	}
	wlr_output_manager_v1_set_configuration(S.outputs, config);
}
static void set_outputs(struct wlr_output_configuration_v1 *config, bool test) {
	bool ok = true;
	struct wlr_output_configuration_head_v1 *head;
	wl_list_for_each(head, &config->heads, link) {
		struct wlr_output *out = head->state.output;
		struct wlr_output_state st;
		wlr_output_state_init(&st);
		wlr_output_head_v1_state_apply(&head->state, &st);
		if (test) ok &= wlr_output_test_state(out, &st);
		else if (wlr_output_commit_state(out, &st)) {
			fix_refresh(out);
			if (head->state.enabled) wlr_output_layout_add(S.layout, out, head->state.x, head->state.y);
		} else ok = false;
		wlr_output_state_finish(&st);
	}
	if (ok) wlr_output_configuration_v1_send_succeeded(config);
	else wlr_output_configuration_v1_send_failed(config);
	wlr_output_configuration_v1_destroy(config);
	if (!test) { arrange(); tell_outputs(); }
}
static void outputs_apply(struct wl_listener *li, void *data) { set_outputs(data, false); }
static void outputs_test(struct wl_listener *li, void *data) { set_outputs(data, true); }
static void output_state(struct wl_listener *li, void *data) {
	struct output *o = wl_container_of(li, o, state);
	const struct wlr_output_event_request_state *e = data;
	wlr_output_commit_state(o->out, e->state);
	fix_refresh(o->out);
	arrange();
	S.cb("monitors", 0, 0, 0, 0, 0, NULL);
	tell_outputs();
}
static bool unplugging;
static void output_destroy(struct wl_listener *li, void *data) {
	struct output *o = wl_container_of(li, o, destroy);
	wl_list_remove(&o->frame.link);
	wl_list_remove(&o->commit.link);
	wl_list_remove(&o->state.link);
	wl_list_remove(&o->destroy.link);
	if (o->sign) wlr_scene_node_destroy(&o->sign->node);
	o->out->data = NULL;
	/* On a real screen every monitor goes when another terminal is shown, and comes back later: all stays as it is. */
	struct layer *l;
	wl_list_for_each(l, &S.layers, link) if (l->surface->output == o->out) l->surface->output = NULL;
	if (!S.session && !unplugging) S.cb("output_gone", 0, 0, 0, 0, 0, NULL);
	warm_forget(o);
	free(o);
}
static void new_output(struct wl_listener *li, void *data) {
	struct wlr_output *out = data;
	wlr_output_init_render(out, S.allocator, S.renderer);
	struct wlr_output_state st;
	wlr_output_state_init(&st);
	wlr_output_state_set_enabled(&st, true);
	struct wlr_output_mode *mode = wlr_output_preferred_mode(out);
	if (mode) wlr_output_state_set_mode(&st, mode);
	if (H.surface && wlr_output_is_wl(out))     /* right from its first picture, or it opens at 1280x720 */
		wlr_output_state_set_custom_mode(&st, H.width, H.height, 0);
	wlr_output_commit_state(out, &st);
	wlr_output_state_finish(&st);
	fix_refresh(out);
	struct output *o = calloc(1, sizeof(*o));
	o->out = out;
	o->whole = S.warm;
	out->data = o;
	LISTEN(&out->events.frame, o->frame, output_frame);
	LISTEN(&out->events.request_state, o->state, output_state);
	LISTEN(&out->events.destroy, o->destroy, output_destroy);
	LISTEN(&out->events.commit, o->commit, output_commit);
	wlr_scene_output_layout_add_output(S.scene_layout, wlr_output_layout_add_auto(S.layout, out),
		wlr_scene_output_create(S.scene, out));
	arrange();
	S.cb("monitors", 0, 0, 0, 0, 0, NULL);
	tell_outputs();
}

/* ---- popups (menus, tooltips) ---- */
/* the monitor here, or the nearest one: all of it, or on the main one only what the bar and the dock leave */
static bool room_at(double x, double y, bool whole, struct wlr_box *room) {
	wlr_output_layout_closest_point(S.layout, NULL, x, y, &x, &y);
	struct wlr_output *out = wlr_output_layout_output_at(S.layout, x, y);
	if (!out) return false;
	wlr_output_layout_get_box(S.layout, out, room);
	if (!whole && out == main_output()) *room = usable;
	return true;
}
/* All of it on the monitor it opens on, and not under the bar or the dock: it flips or slides as its program allows. */
static void popup_place(struct wlr_xdg_popup *popup) {
	struct wlr_surface *root = popup->parent;       /* a menu may hang on a menu */
	struct wlr_xdg_surface *xdg;
	while ((xdg = wlr_xdg_surface_try_from_wlr_surface(root)) && xdg->role == WLR_XDG_SURFACE_ROLE_POPUP)
		root = xdg->popup->parent;
	int x = 0, y = 0, at_x, at_y;           /* where the corner of the root's surface is */
	bool whole = true;                      /* Soul's own parts and a full screen window may use all of the monitor */
	struct layer *l;
	if (xdg && xdg->data) {
		struct wlr_scene_tree *body = xdg->data;
		wlr_scene_node_coords(&body->node, &x, &y);
		x -= xdg->geometry.x;
		y -= xdg->geometry.y;
		struct window *w;
		wl_list_for_each(w, &S.windows, link) if (w->top && w->top->base == xdg) whole = w->fullscreen;
	} else wl_list_for_each(l, &S.layers, link)
		if (l->surface->surface == root) wlr_scene_node_coords(&l->scene->tree->node, &x, &y);
	const struct wlr_box *anchor = &popup->scheduled.rules.anchor_rect;
	wlr_xdg_popup_get_toplevel_coords(popup, anchor->x + anchor->width / 2, anchor->y + anchor->height / 2, &at_x, &at_y);
	struct wlr_box room;
	if (!room_at(x + at_x, y + at_y, whole, &room)) { wlr_xdg_surface_schedule_configure(popup->base); return; }
	room.x -= x;
	room.y -= y;
	wlr_xdg_popup_unconstrain_from_box(popup, &room);
}
static void popup_commit(struct wl_listener *li, void *data) {
	struct popup *p = wl_container_of(li, p, commit);
	if (p->popup->base->initial_commit) popup_place(p->popup);
}
static void popup_reposition(struct wl_listener *li, void *data) {
	struct popup *p = wl_container_of(li, p, reposition);
	popup_place(p->popup);
}
static void popup_destroy(struct wl_listener *li, void *data) {
	struct popup *p = wl_container_of(li, p, destroy);
	wl_list_remove(&p->commit.link);
	wl_list_remove(&p->reposition.link);
	wl_list_remove(&p->destroy.link);
	free(p);
}
static void add_popup(struct wlr_xdg_popup *popup, struct wlr_scene_tree *parent) {
	struct popup *p = calloc(1, sizeof(*p));
	p->popup = popup;
	popup->base->data = wlr_scene_xdg_surface_create(parent, popup->base);
	LISTEN(&popup->base->surface->events.commit, p->commit, popup_commit);
	LISTEN(&popup->events.reposition, p->reposition, popup_reposition);
	LISTEN(&popup->events.destroy, p->destroy, popup_destroy);
}
static void new_popup(struct wl_listener *li, void *data) {
	struct wlr_xdg_popup *popup = data;
	struct wlr_xdg_surface *parent =
		popup->parent ? wlr_xdg_surface_try_from_wlr_surface(popup->parent) : NULL;
	if (parent && parent->data) add_popup(popup, parent->data);   /* a layer's popup comes by layer_popup */
}

/* ---- layers ---- */
/* The one place that says who has the keyboard: a layer that wants it (the circle's menu, the bar while its menu is
 * open), else the active window. */
static void give_keyboard(void) {
	struct wlr_surface *to = S.focused && !S.locked ? win_surface(S.focused) : NULL;
	/* a program's open menu keeps the keyboard where it is; a layer gets it all the same, for the menu is its own */
	void (*enter)(struct wlr_seat *, struct wlr_surface *, const uint32_t[], size_t, const struct wlr_keyboard_modifiers *) =
		wlr_seat_keyboard_notify_enter;
	struct layer *l;
	wl_list_for_each(l, &S.layers, link)
		if (l->surface->surface->mapped && (!S.locked || l->scene->tree->node.parent == S.trees[LOCK]) && l->surface->current.keyboard_interactive ==
				ZWLR_LAYER_SURFACE_V1_KEYBOARD_INTERACTIVITY_EXCLUSIVE) { to = l->surface->surface; enter = wlr_seat_keyboard_enter; break; }
	struct wlr_keyboard *kb = wlr_seat_get_keyboard(S.seat);
	if (!to) wlr_seat_keyboard_notify_clear_focus(S.seat);
	else if (kb) enter(S.seat, to, kb->keycodes, kb->num_keycodes, &kb->modifiers);
	else enter(S.seat, to, NULL, 0, NULL);
}
static void layer_commit(struct wl_listener *li, void *data) {
	struct layer *l = wl_container_of(li, l, commit);
	if (l->surface->initial_commit || l->surface->current.committed) arrange();
	if (l->surface->current.committed & WLR_LAYER_SURFACE_V1_STATE_KEYBOARD_INTERACTIVITY) give_keyboard();
}
static void layer_mapped(struct wl_listener *li, void *data) { arrange(); give_keyboard(); }
static void layer_popup(struct wl_listener *li, void *data) {
	struct layer *l = wl_container_of(li, l, popup);
	add_popup(data, l->scene->tree);
}
static void layer_destroy(struct wl_listener *li, void *data) {
	struct layer *l = wl_container_of(li, l, destroy);
	wl_list_remove(&l->map.link);
	wl_list_remove(&l->unmap.link);
	wl_list_remove(&l->commit.link);
	wl_list_remove(&l->popup.link);
	wl_list_remove(&l->destroy.link);
	wl_list_remove(&l->link);
	free(l);
	arrange();
}
static void new_layer(struct wl_listener *li, void *data) {
	static const int tree_of[] = { BACKGROUND, BOTTOM, TOP, OVERLAY };
	struct wlr_layer_surface_v1 *surface = data;
	if (!surface->output) surface->output = main_output();
	if (!surface->output) { wlr_layer_surface_v1_destroy(surface); return; }
	struct layer *l = calloc(1, sizeof(*l));
	l->surface = surface;
	bool lock = S.locked && !strcmp(surface->namespace, "soul-lock");
	l->scene = wlr_scene_layer_surface_v1_create(S.trees[lock ? LOCK : tree_of[surface->pending.layer]], surface);
	LISTEN(&surface->surface->events.map, l->map, layer_mapped);
	LISTEN(&surface->surface->events.unmap, l->unmap, layer_mapped);
	LISTEN(&surface->surface->events.commit, l->commit, layer_commit);
	LISTEN(&surface->events.new_popup, l->popup, layer_popup);
	LISTEN(&surface->events.destroy, l->destroy, layer_destroy);
	wl_list_insert(&S.layers, &l->link);
}

/* ---- who draws the title bar ----
 * Soul, for each program that asks in one of two protocols and doesn't want to do it itself. One that never asks draws
 * its own, as GNOME's programs do. */
static bool wants_bar(struct window *w) {
	if (w->x) return !(w->x->decorations & WLR_XWAYLAND_SURFACE_DECORATIONS_NO_TITLE);
	struct wlr_xdg_toplevel_decoration_v1 *d;
	wl_list_for_each(d, &S.decorations->decorations, link)
		if (d->toplevel == w->top) return d->requested_mode != WLR_XDG_TOPLEVEL_DECORATION_V1_MODE_CLIENT_SIDE;
	struct wlr_server_decoration *k;
	wl_list_for_each(k, &S.kde_decorations->decorations, link)
		if (k->surface == win_surface(w)) return k->mode == WLR_SERVER_DECORATION_MANAGER_MODE_SERVER;
	return false;
}
static void decide_bar(struct window *w) {
	struct wlr_xdg_toplevel_decoration_v1 *d;
	wl_list_for_each(d, &S.decorations->decorations, link)
		if (d->toplevel == w->top && w->top->base->initialized)
			wlr_xdg_toplevel_decoration_v1_set_mode(d, wants_bar(w) ? WLR_XDG_TOPLEVEL_DECORATION_V1_MODE_SERVER_SIDE :
				WLR_XDG_TOPLEVEL_DECORATION_V1_MODE_CLIENT_SIDE);
	if (!w->top->base->surface->mapped || wants_bar(w) == (w->bar != NULL)) return;
	bar_set(w, wants_bar(w));
	S.cb("bar", w->id, 0, 0, 0, 0, NULL);           /* it changed its mind while it is open */
}
static void decoration_mode(struct wl_listener *li, void *data) {
	struct decoration *d = wl_container_of(li, d, mode);
	struct window *w;
	wl_list_for_each(w, &S.windows, link)
		if (w->top && (d->xdg ? d->xdg->toplevel == w->top : d->kde->surface == w->top->base->surface)) decide_bar(w);
}
static void decoration_destroy(struct wl_listener *li, void *data) {
	struct decoration *d = wl_container_of(li, d, destroy);
	wl_list_remove(&d->mode.link);
	wl_list_remove(&d->destroy.link);
	free(d);
}
static void new_decoration(struct wl_listener *li, void *data) {
	struct decoration *d = calloc(1, sizeof(*d));
	d->xdg = data;
	LISTEN(&d->xdg->events.request_mode, d->mode, decoration_mode);
	LISTEN(&d->xdg->events.destroy, d->destroy, decoration_destroy);
	decoration_mode(&d->mode, NULL);
}
static void new_kde_decoration(struct wl_listener *li, void *data) {
	struct decoration *d = calloc(1, sizeof(*d));
	d->kde = data;
	LISTEN(&d->kde->events.mode, d->mode, decoration_mode);
	LISTEN(&d->kde->events.destroy, d->destroy, decoration_destroy);
}
/* "Who draws the bar here?" GTK asks it once for each program, and "Soul" means: a window without a header bar of its own
 * leaves the bar to Soul. A program that asks again, itself, has a header bar and wants to know whether to hide it, with
 * all its buttons, as Ghostty does: "you". wlroots reads the answer right after it made the thing that carries it. */
static void client_made(struct wl_listener *li, void *resource) {
	struct client *c = wl_container_of(li, c, made);
	bool asks = !strcmp(wl_resource_get_class(resource), "org_kde_kwin_server_decoration_manager");
	S.kde_decorations->default_mode = asks && c->asked ? WLR_SERVER_DECORATION_MANAGER_MODE_CLIENT :
		WLR_SERVER_DECORATION_MANAGER_MODE_SERVER;
	c->asked |= asks;
}
static void client_gone(struct wl_listener *li, void *data) {
	struct client *c = wl_container_of(li, c, gone);
	wl_list_remove(&c->made.link);
	wl_list_remove(&c->gone.link);
	free(c);
}
static void new_client(struct wl_listener *li, void *client) {
	struct client *c = calloc(1, sizeof(*c));
	c->made.notify = client_made;
	c->gone.notify = client_gone;
	wl_client_add_resource_created_listener(client, &c->made);
	wl_client_add_destroy_listener(client, &c->gone);
}

/* ---- where a GTK program's own commands are, see protocol/gtk-shell.xml ---- */
static void gtk_bus(struct wl_client *client, struct wl_resource *res, const char *id, const char *app_menu, const char *menus,
		const char *window, const char *app, const char *name) {
	struct wlr_surface *surface = wl_resource_get_user_data(res);     /* it may be gone: only compared, never used */
	struct window *w;
	wl_list_for_each(w, &S.windows, link) {
		if (!w->top || w->top->base->surface != surface || wl_resource_get_client(surface->resource) != client) continue;
		char text[4096];
		snprintf(text, sizeof(text), "%s\n%s\n%s\n%s", name ? name : "", window ? window : "", app ? app : "", menus ? menus : "");
		S.cb("bus", w->id, 0, 0, 0, 0, text);
		return;
	}
}
static void gtk_nothing(struct wl_client *client, struct wl_resource *res) {}
static void gtk_present(struct wl_client *client, struct wl_resource *res, uint32_t time) {}
static const struct gtk_surface1_interface gtk_surface = {
	.set_dbus_properties = gtk_bus, .set_modal = gtk_nothing, .unset_modal = gtk_nothing, .present = gtk_present };
static void gtk_get_surface(struct wl_client *client, struct wl_resource *shell, uint32_t id, struct wl_resource *surface) {
	struct wl_resource *res = wl_resource_create(client, &gtk_surface1_interface, 1, id);
	if (!res) wl_client_post_no_memory(client);
	else wl_resource_set_implementation(res, &gtk_surface, wlr_surface_from_resource(surface), NULL);
}
static void gtk_startup(struct wl_client *client, struct wl_resource *shell, const char *id) {}
static void gtk_bell(struct wl_client *client, struct wl_resource *shell, struct wl_resource *surface) {}
static const struct gtk_shell1_interface gtk_shell = {
	.get_gtk_surface = gtk_get_surface, .set_startup_id = gtk_startup, .system_bell = gtk_bell };
static void gtk_bind(struct wl_client *client, void *data, uint32_t version, uint32_t id) {
	struct wl_resource *res = wl_resource_create(client, &gtk_shell1_interface, 1, id);
	if (!res) { wl_client_post_no_memory(client); return; }
	wl_resource_set_implementation(res, &gtk_shell, NULL, NULL);
	gtk_shell1_send_capabilities(res, 0);           /* a program keeps the menus it shows in its window */
}

/* ---- windows ---- */
/* The program may name a monitor: its middle goes along. */
static void wants_fullscreen(struct window *w) {
	struct wlr_box box = {0};
	if (w->top->requested.fullscreen_output)
		wlr_output_layout_get_box(S.layout, w->top->requested.fullscreen_output, &box);
	S.cb("fullscreen", w->id, w->top->requested.fullscreen, !wlr_box_empty(&box),
		box.x + box.width / 2, box.y + box.height / 2, NULL);
}
static void win_map(struct wl_listener *li, void *data) {
	struct window *w = wl_container_of(li, w, map);
	w->maximized = w->fullscreen = false;
	bar_set(w, wants_bar(w));
	S.cb("title", w->id, 0, 0, 0, 0, w->top->title);
	S.cb("map", w->id, win_width(w), win_height(w), 0, 0, w->top->app_id);
	/* asked before it was open */
	if (w->top->requested.maximized) S.cb("maximize", w->id, true, 0, 0, 0, NULL);
	if (w->top->requested.fullscreen) wants_fullscreen(w);
}
static void win_unmap(struct wl_listener *li, void *data) {
	struct window *w = wl_container_of(li, w, unmap);
	if (S.focused == w) S.focused = NULL;
	if (S.grab == w->id) S.grab = 0;
	bar_set(w, false);
	S.cb("unmap", w->id, 0, 0, 0, 0, NULL);
}
/* A program draws when it is told that its last picture was shown, and a hidden one is never told: it would keep its old
 * size until it is seen again. So after a new size it is told a few times, not for ever: a hidden film must not play on. */
static void told_shown(struct wlr_surface *surface, int x, int y, void *now) { wlr_surface_send_frame_done(surface, now); }
static void draw_hidden(struct window *w) {
	if (!w->top || !w->owed || w->tree->node.enabled) return;
	struct timespec now;
	clock_gettime(CLOCK_MONOTONIC, &now);
	w->owed--;
	wlr_surface_for_each_surface(w->top->base->surface, told_shown, &now);
}
static void win_commit(struct wl_listener *li, void *data) {
	struct window *w = wl_container_of(li, w, commit);
	w->commits++;
	if (w->top->base->initial_commit) {
		wlr_xdg_toplevel_set_size(w->top, 0, 0);
		decide_bar(w);
	}
	if (w->bar && w->drawn != win_width(w)) bar_draw(w);
	draw_hidden(w);
}
static void win_move(struct wl_listener *li, void *data) {
	struct window *w = wl_container_of(li, w, move);
	S.cb("move", w->id, S.cursor->x, S.cursor->y, 0, 0, NULL);
}
static void win_resize(struct wl_listener *li, void *data) {
	struct window *w = wl_container_of(li, w, resize);
	struct wlr_xdg_toplevel_resize_event *e = data;
	S.cb("resize", w->id, S.cursor->x, S.cursor->y, e->edges, 0, NULL);
}
static void win_maximize(struct wl_listener *li, void *data) {
	struct window *w = wl_container_of(li, w, maximize);
	if (!w->top->base->initialized) return;
	if (w->top->base->surface->mapped) S.cb("maximize", w->id, w->top->requested.maximized, 0, 0, 0, NULL);
	wlr_xdg_surface_schedule_configure(w->top->base);
}
static void win_minimize(struct wl_listener *li, void *data) {
	struct window *w = wl_container_of(li, w, minimize);
	if (w->top->requested.minimized && w->top->base->surface->mapped) S.cb("minimize", w->id, 0, 0, 0, 0, NULL);
}
static void win_fullscreen(struct wl_listener *li, void *data) {
	struct window *w = wl_container_of(li, w, fullscreened);
	if (!w->top->base->initialized) return;
	if (w->top->base->surface->mapped) wants_fullscreen(w);
	wlr_xdg_surface_schedule_configure(w->top->base);
}
static void win_title(struct wl_listener *li, void *data) {
	struct window *w = wl_container_of(li, w, title);
	S.cb("title", w->id, 0, 0, 0, 0, w->top->title);
}
static void win_destroy(struct wl_listener *li, void *data) {
	struct window *w = wl_container_of(li, w, destroy);
	struct wl_listener *all[] = { &w->map, &w->unmap, &w->commit, &w->destroy, &w->move, &w->resize,
		&w->maximize, &w->minimize, &w->fullscreened, &w->title };
	for (size_t i = 0; i < sizeof(all) / sizeof(*all); i++) wl_list_remove(&all[i]->link);
	wl_list_remove(&w->link);
	wlr_scene_node_destroy(&w->tree->node);
	keep_picture(&w->words, NULL);
	free(w);
}
static void new_top(struct wl_listener *li, void *data) {
	struct wlr_xdg_toplevel *top = data;
	struct window *w = calloc(1, sizeof(*w));
	w->id = ++S.next_id;
	w->top = top;
	w->tree = wlr_scene_tree_create(S.trees[WINDOWS]);
	w->body = wlr_scene_xdg_surface_create(w->tree, top->base);
	w->tree->node.data = w;
	top->base->data = w->body;
	LISTEN(&top->base->surface->events.map, w->map, win_map);
	LISTEN(&top->base->surface->events.unmap, w->unmap, win_unmap);
	LISTEN(&top->base->surface->events.commit, w->commit, win_commit);
	LISTEN(&top->events.destroy, w->destroy, win_destroy);
	LISTEN(&top->events.request_move, w->move, win_move);
	LISTEN(&top->events.request_resize, w->resize, win_resize);
	LISTEN(&top->events.request_maximize, w->maximize, win_maximize);
	LISTEN(&top->events.request_minimize, w->minimize, win_minimize);
	LISTEN(&top->events.request_fullscreen, w->fullscreened, win_fullscreen);
	LISTEN(&top->events.set_title, w->title, win_title);
	wl_list_insert(&S.windows, &w->link);
}

/* ---- X11 windows, through Xwayland ----
 * A menu or a tooltip (override_redirect) places itself: it is shown there, and Python never hears of it. */
static bool x_ours(struct window *w) { return w->tree && w->tree->node.data; }
/* An X11 menu chose its place itself, and may know only the box around all monitors. When it is not whole where it is, it
 * goes beside the pointer it opened under, so that letting the button go chooses nothing. */
static void x_menu_place(struct window *menu) {
	struct wlr_xwayland_surface *x = menu->x;
	struct wlr_box r;
	int w = x->width, h = x->height;
	if (!room_at(x->x, x->y, S.focused && S.focused->fullscreen, &r) || w > r.width || h > r.height) return;
	int nx = x->x < r.x ? r.x : x->x + w > r.x + r.width ? r.x + r.width - w : x->x;
	int ny = x->y < r.y ? r.y : x->y + h > r.y + r.height ? r.y + r.height - h : x->y;
	if (nx == x->x && ny == x->y) return;
	int px = S.cursor->x, py = S.cursor->y;
	if (px >= nx && px < nx + w && py >= ny && py < ny + h && px - w >= r.x) nx = px - w;
	wlr_xwayland_surface_configure(x, nx, ny, w, h);        /* wlroots tells nobody of a move that we made */
	wlr_scene_node_set_position(&menu->tree->node, nx, ny);
}
static void x_map(struct wl_listener *li, void *data) {
	struct window *w = wl_container_of(li, w, map);
	struct wlr_xwayland_surface *x = w->x;
	w->tree = wlr_scene_tree_create(S.trees[x->override_redirect ? FULL : WINDOWS]);
	w->body = wlr_scene_subsurface_tree_create(w->tree, x->surface);
	if (x->override_redirect) {
		wlr_scene_node_set_position(&w->tree->node, x->x, x->y);
		if (!wlr_xwayland_surface_has_window_type(x, WLR_XWAYLAND_NET_WM_WINDOW_TYPE_DND)) x_menu_place(w);
		return;
	}
	w->tree->node.data = w;
	w->maximized = w->fullscreen = false;
	bar_set(w, wants_bar(w));
	S.cb("title", w->id, 0, 0, 0, 0, x->title);
	S.cb("map", w->id, win_width(w), win_height(w), 0, 0, x->class ? x->class : x->title);
	if (x->fullscreen) S.cb("fullscreen", w->id, 1, 0, 0, 0, NULL);
	else if (x->maximized_horz && x->maximized_vert) S.cb("maximize", w->id, 1, 0, 0, 0, NULL);
}
static void x_unmap(struct wl_listener *li, void *data) {
	struct window *w = wl_container_of(li, w, unmap);
	if (!w->tree) return;
	if (S.focused == w) S.focused = NULL;
	if (S.grab == w->id) S.grab = 0;
	if (x_ours(w)) S.cb("unmap", w->id, 0, 0, 0, 0, NULL);
	wlr_scene_node_destroy(&w->tree->node);
	w->tree = w->body = w->bar = NULL;
}
static void x_commit(struct wl_listener *li, void *data) {
	struct window *w = wl_container_of(li, w, commit);
	w->commits++;
}
static void x_associate(struct wl_listener *li, void *data) {
	struct window *w = wl_container_of(li, w, associate);
	LISTEN(&w->x->surface->events.map, w->map, x_map);
	LISTEN(&w->x->surface->events.unmap, w->unmap, x_unmap);
	LISTEN(&w->x->surface->events.commit, w->commit, x_commit);
}
static void x_dissociate(struct wl_listener *li, void *data) {
	struct window *w = wl_container_of(li, w, dissociate);
	wl_list_remove(&w->map.link);
	wl_list_remove(&w->commit.link);
	wl_list_remove(&w->unmap.link);
}
/* Before it is shown it may have any place and size; later the place is ours, and all of it while it fills the screen. */
static void x_configure(struct wl_listener *li, void *data) {
	struct window *w = wl_container_of(li, w, configure);
	struct wlr_xwayland_surface_configure_event *e = data;
	if (!x_ours(w)) wlr_xwayland_surface_configure(w->x, e->x, e->y, e->width, e->height);
	else if (w->maximized || w->fullscreen) x_place(w, w->x->width, w->x->height);
	else x_place(w, e->width, e->height);
}
static void x_geometry(struct wl_listener *li, void *data) {
	struct window *w = wl_container_of(li, w, geometry);
	if (x_ours(w)) bar_draw(w);
	else if (w->tree) wlr_scene_node_set_position(&w->tree->node, w->x->x, w->x->y);
}
static void x_move(struct wl_listener *li, void *data) {
	struct window *w = wl_container_of(li, w, move);
	if (x_ours(w)) S.cb("move", w->id, S.cursor->x, S.cursor->y, 0, 0, NULL);
}
static void x_resize(struct wl_listener *li, void *data) {
	struct window *w = wl_container_of(li, w, resize);
	struct wlr_xwayland_resize_event *e = data;
	if (x_ours(w)) S.cb("resize", w->id, S.cursor->x, S.cursor->y, e->edges, 0, NULL);
}
static void x_maximize(struct wl_listener *li, void *data) {
	struct window *w = wl_container_of(li, w, maximize);
	if (x_ours(w)) S.cb("maximize", w->id, w->x->maximized_horz && w->x->maximized_vert, 0, 0, 0, NULL);
}
static void x_minimize(struct wl_listener *li, void *data) {
	struct window *w = wl_container_of(li, w, minimize);
	struct wlr_xwayland_minimize_event *e = data;
	if (x_ours(w) && e->minimize) S.cb("minimize", w->id, 0, 0, 0, 0, NULL);
}
static void x_fullscreen(struct wl_listener *li, void *data) {
	struct window *w = wl_container_of(li, w, fullscreened);
	if (x_ours(w)) S.cb("fullscreen", w->id, w->x->fullscreen, 0, 0, 0, NULL);
}
static void x_title(struct wl_listener *li, void *data) {
	struct window *w = wl_container_of(li, w, title);
	if (x_ours(w)) S.cb("title", w->id, 0, 0, 0, 0, w->x->title);
}
static void x_destroy(struct wl_listener *li, void *data) {
	struct window *w = wl_container_of(li, w, destroy);
	struct wl_listener *all[] = { &w->destroy, &w->move, &w->resize, &w->maximize, &w->minimize, &w->fullscreened,
		&w->title, &w->associate, &w->dissociate, &w->configure, &w->geometry };
	for (size_t i = 0; i < sizeof(all) / sizeof(*all); i++) wl_list_remove(&all[i]->link);
	wl_list_remove(&w->link);
	keep_picture(&w->words, NULL);
	free(w);
}
static void new_x11(struct wl_listener *li, void *data) {
	struct wlr_xwayland_surface *x = data;
	struct window *w = calloc(1, sizeof(*w));
	w->id = ++S.next_id;
	w->x = x;
	LISTEN(&x->events.destroy, w->destroy, x_destroy);
	LISTEN(&x->events.associate, w->associate, x_associate);
	LISTEN(&x->events.dissociate, w->dissociate, x_dissociate);
	LISTEN(&x->events.request_configure, w->configure, x_configure);
	LISTEN(&x->events.set_geometry, w->geometry, x_geometry);
	LISTEN(&x->events.request_move, w->move, x_move);
	LISTEN(&x->events.request_resize, w->resize, x_resize);
	LISTEN(&x->events.request_maximize, w->maximize, x_maximize);
	LISTEN(&x->events.request_minimize, w->minimize, x_minimize);
	LISTEN(&x->events.request_fullscreen, w->fullscreened, x_fullscreen);
	LISTEN(&x->events.set_title, w->title, x_title);
	wl_list_insert(&S.windows, &w->link);
}
/* Xwayland lets in this user only; programs started with sudo come too: root could anyway. */
static void x_ready(struct wl_listener *li, void *data) {
	static const char root[] = "localuser\0root";
	xcb_connection_t *c = wlr_xwayland_get_xwm_connection(S.xwayland);
	if (!c) return;
	xcb_change_hosts(c, XCB_HOST_MODE_INSERT, XCB_FAMILY_SERVER_INTERPRETED, sizeof(root) - 1, (const uint8_t *)root);
	xcb_flush(c);
}
/* Xwayland starts with Soul, not with the first X11 program: it would answer that one before x_ready, and refuse sudo. */
static void x_start(struct wlr_compositor *compositor) {
	if (!getenv("WLR_XWAYLAND") && access("/usr/bin/Xwayland", X_OK) != 0) return;
	if (!(S.xwayland = wlr_xwayland_create(S.display, compositor, false))) return;
	LISTEN(&S.xwayland->events.new_surface, S.new_x11, new_x11);
	LISTEN(&S.xwayland->events.ready, S.x11_ready, x_ready);
	wlr_xwayland_set_seat(S.xwayland, S.seat);
	wlr_xcursor_manager_load(S.xcursor, 1);
	struct wlr_xcursor *arrow = wlr_xcursor_manager_get_xcursor(S.xcursor, "default", 1);
	if (arrow) wlr_xwayland_set_cursor(S.xwayland, wlr_xcursor_image_get_buffer(arrow->images[0]),
		arrow->images[0]->hotspot_x, arrow->images[0]->hotspot_y);
	S.cb("x11", 0, 0, 0, 0, 0, S.xwayland->display_name);
}
/* a press on the title bar that Soul drew */
static void close_window(struct window *w) {
	if (w->x) wlr_xwayland_surface_close(w->x);
	else wlr_xdg_toplevel_send_close(w->top);
}
static struct { int id, x, y; uint32_t time; } bar_last;        /* the press before, for a double click */
static void bar_press(struct window *w, uint32_t time) {
	int button = bar_button(w), x = S.cursor->x, y = S.cursor->y;
	bool twice = !button && bar_last.id == w->id && time - bar_last.time < 400;
	bar_last.id = button || twice ? 0 : w->id;
	bar_last.x = x; bar_last.y = y; bar_last.time = time;
	if (button == 1) close_window(w);
	else if (button == 2) S.cb("minimize", w->id, 0, 0, 0, 0, NULL);
	else if (button == 3) S.cb("fullscreen", w->id, 1, 0, 0, 0, NULL);
	else if (twice) S.cb("maximize", w->id, !w->maximized, 0, 0, 0, NULL);
	else S.cb("move", w->id, S.cursor->x, S.cursor->y, 0, 0, NULL);
}

/* ---- pointer ---- */
static struct window *under(struct wlr_surface **surface, double *sx, double *sy) {
	*surface = NULL;
	struct wlr_scene_node *n = NULL;        /* tree by tree: the inspector's outline is in none of them */
	for (int i = TREES - 1; i >= 0 && !n; i--) n = wlr_scene_node_at(&S.trees[i]->node, S.cursor->x, S.cursor->y, sx, sy);
	if (!n) return NULL;
	struct wlr_scene_surface *ss = n->type != WLR_SCENE_NODE_BUFFER ? NULL :
		wlr_scene_surface_try_from_buffer(wlr_scene_buffer_from_node(n));
	if (ss) *surface = ss->surface;
	struct wlr_scene_tree *t = n->parent;
	while (t && !t->node.data) t = t->node.parent;
	return t ? t->node.data : NULL;
}
static void pointer_moved(uint32_t time) {
	wlr_scene_node_set_position(&S.dragged->node, S.cursor->x, S.cursor->y);
	if (S.grab) {   /* only a drag costs a Python call per motion */
		S.cb("drag", S.grab, S.cursor->x, S.cursor->y, 0, 0, NULL);
		return;
	}
	if (S.seat->pointer_state.button_count > 0 && S.seat->pointer_state.focused_surface && !S.seat->drag) {
		/* a held button keeps its surface: a selection may leave the window; what a program drags goes from one to another */
		wlr_seat_pointer_notify_motion(S.seat, time, S.cursor->x - S.from_x, S.cursor->y - S.from_y);
		return;
	}
	if (S.follow) S.cb("motion", 0, S.cursor->x, S.cursor->y, 0, 0, NULL);
	double sx, sy;
	struct wlr_surface *surface;
	struct window *w = under(&surface, &sx, &sy);
	set_hot(w, w && !surface && !S.overview && !S.seat->drag ? bar_button(w) : 0);
	if (!surface) {
		wlr_cursor_set_xcursor(S.cursor, S.xcursor, "default");
		wlr_seat_pointer_notify_clear_focus(S.seat);            /* a drag hears of it too */
		return;
	}
	S.from_x = S.cursor->x - sx;
	S.from_y = S.cursor->y - sy;
	wlr_seat_pointer_notify_enter(S.seat, surface, sx, sy);
	wlr_seat_pointer_notify_motion(S.seat, time, sx, sy);
}
static void press(uint32_t time, uint32_t button, enum wl_pointer_button_state state) {
	S.tap = false;
	if (S.seat->drag) {             /* let go: what lies under the pointer gets it, then the pointer is there as always */
		wlr_seat_pointer_notify_button(S.seat, time, button, state);
		if (!S.seat->drag) pointer_moved(time);
		return;
	}
	if (state == WL_POINTER_BUTTON_STATE_PRESSED) {
		double sx, sy;
		struct wlr_surface *surface;
		struct window *w = under(&surface, &sx, &sy);
		struct wlr_keyboard *kb = wlr_seat_get_keyboard(S.seat);
		if (S.cb("button", w ? w->id : 0, S.cursor->x, S.cursor->y, button,
				kb ? wlr_keyboard_get_modifiers(kb) : 0, surface ? "surface" : NULL)) return;
		if (w && w->bar && !surface) {
			if (button == 0x110) bar_press(w, time);
			return;
		}
	} else if (S.grab) {
		if (abs((int)S.cursor->x - bar_last.x) + abs((int)S.cursor->y - bar_last.y) > 4) bar_last.id = 0;   /* a drag */
		S.grab = 0;
		S.cb("drop", 0, 0, 0, 0, 0, NULL);
		wlr_seat_pointer_notify_button(S.seat, time, button, state);
		pointer_moved(time);
		return;
	}
	wlr_seat_pointer_notify_button(S.seat, time, button, state);
}
/* ---- drag and drop, from a program to itself or to another ---- */
static void ask_drag(struct wl_listener *li, void *data) {
	struct wlr_seat_request_start_drag_event *e = data;
	if (!S.locked && !S.grab && wlr_seat_validate_pointer_grab_serial(S.seat, e->origin, e->serial)) {
		wlr_seat_start_pointer_drag(S.seat, e->drag, e->serial);
		pointer_moved(now_ms());
	} else if (e->drag->source) wlr_data_source_destroy(e->drag->source);
}
static void drag_started(struct wl_listener *li, void *data) {
	struct wlr_drag *drag = data;
	if (drag->icon) wlr_scene_drag_icon_create(S.dragged, drag->icon);      /* it goes by itself */
}
static void end_drag(void) {            /* nobody gets it: Escape, the lock */
	if (!S.seat->drag) return;
	if (S.seat->drag->source) wlr_data_source_destroy(S.seat->drag->source);
	else wlr_seat_pointer_end_grab(S.seat);
	pointer_moved(now_ms());
}
static void on_motion(struct wl_listener *li, void *data) {
	struct wlr_pointer_motion_event *e = data;
	wlr_cursor_move(S.cursor, &e->pointer->base, e->delta_x, e->delta_y);
	pointer_moved(e->time_msec);
}
static void on_motion_abs(struct wl_listener *li, void *data) {
	struct wlr_pointer_motion_absolute_event *e = data;
	wlr_cursor_warp_absolute(S.cursor, &e->pointer->base, e->x, e->y);
	pointer_moved(e->time_msec);
}
static void on_button(struct wl_listener *li, void *data) {
	struct wlr_pointer_button_event *e = data;
	press(e->time_msec, e->button, e->state);
}
static void on_axis(struct wl_listener *li, void *data) {
	struct wlr_pointer_axis_event *e = data;
	wlr_seat_pointer_notify_axis(S.seat, e->time_msec, e->orientation, e->delta, e->delta_discrete,
		e->source, e->relative_direction);
}
static void on_frame(struct wl_listener *li, void *data) { wlr_seat_pointer_notify_frame(S.seat); }
static void on_set_cursor(struct wl_listener *li, void *data) {
	struct wlr_seat_pointer_request_set_cursor_event *e = data;
	if (S.seat->pointer_state.focused_client == e->seat_client)
		wlr_cursor_set_surface(S.cursor, e->surface, e->hotspot_x, e->hotspot_y);
}
static void on_set_selection(struct wl_listener *li, void *data) {
	struct wlr_seat_request_set_selection_event *e = data;
	wlr_seat_set_selection(S.seat, e->source, e->serial);
}

static void on_set_primary(struct wl_listener *li, void *data) {
	struct wlr_seat_request_set_primary_selection_event *e = data;
	wlr_seat_set_primary_selection(S.seat, e->source, e->serial);
}

/* ---- the engine that writes Chinese, Japanese, Korean ----
 * A program says that a text field of its own wants words (text-input-v3), the engine gets the keys and gives words back
 * (input-method-v2); both only talk to us. Soul's own fields, the lock's too, are layers, and never go to the engine. */
enum { HANGS = 10 };
static void tell_engine(void) {         /* what the field says of itself: the words around, what it is for */
	const struct wlr_text_input_v3 *in = S.writing->in;
	if (in->active_features & WLR_TEXT_INPUT_V3_FEATURE_SURROUNDING_TEXT) {
		wlr_input_method_v2_send_surrounding_text(S.engine, in->current.surrounding.text,
			in->current.surrounding.cursor, in->current.surrounding.anchor);
		wlr_input_method_v2_send_text_change_cause(S.engine, in->current.text_change_cause);
	}
	if (in->active_features & WLR_TEXT_INPUT_V3_FEATURE_CONTENT_TYPE)
		wlr_input_method_v2_send_content_type(S.engine, in->current.content_type.hint, in->current.content_type.purpose);
	wlr_input_method_v2_send_done(S.engine);
}
static void stop_writing(void) {
	if (!S.writing) return;
	S.writing = NULL;
	if (!S.engine) return;
	wlr_input_method_v2_send_deactivate(S.engine);
	wlr_input_method_v2_send_done(S.engine);
}
/* The keyboard went to another surface, or a language was chosen or left. With letters no program hears of any of this. */
static void words_go_to(struct wlr_surface *to) {
	struct text *t;
	if (to && (!S.writes || wlr_layer_surface_v1_try_from_wlr_surface(wlr_surface_get_root_surface(to)))) to = NULL;
	if (S.writing && S.writing->in->focused_surface != to) stop_writing();
	wl_list_for_each(t, &S.texts, link) {
		if (t->in->focused_surface == to) continue;
		if (t->in->focused_surface) wlr_text_input_v3_send_leave(t->in);
		if (to && wl_resource_get_client(t->in->resource) == wl_resource_get_client(to->resource))
			wlr_text_input_v3_send_enter(t->in, to);
	}
}
static void focus_changed(struct wl_listener *li, void *data) {
	struct wlr_seat_keyboard_focus_change_event *e = data;
	words_go_to(e->new_surface);
}
/* A password goes to its field letter by letter, and no engine sees or keeps it: IBus itself would write Chinese there. */
static bool secret(const struct wlr_text_input_v3 *in) {
	enum { PASSWORD = 8, PIN = 9, HIDDEN = 0x40, SENSITIVE = 0x80 };        /* text-input-v3's numbers */
	uint32_t is = in->current.content_type.purpose, hint = in->current.content_type.hint;
	return in->active_features & WLR_TEXT_INPUT_V3_FEATURE_CONTENT_TYPE &&
		(is == PASSWORD || is == PIN || hint & (HIDDEN | SENSITIVE));
}
static void text_enable(struct wl_listener *li, void *data) {
	struct text *t = wl_container_of(li, t, enable);
	if (!S.writes) return;
	if (secret(t->in)) {
		stop_writing();
		return;
	}
	if (S.writing) stop_writing();
	S.writing = t;
	wlr_input_method_v2_send_activate(S.engine);
	tell_engine();
}
static void text_commit(struct wl_listener *li, void *data) {
	struct text *t = wl_container_of(li, t, commit);
	if (t == S.writing && secret(t->in)) stop_writing();
	else if (t == S.writing) tell_engine();
	else if (S.writes && t->in->current_enabled && t->in->focused_surface && !secret(t->in)) text_enable(&t->enable, NULL);
}
static void text_disable(struct wl_listener *li, void *data) {
	struct text *t = wl_container_of(li, t, disable);
	if (t == S.writing) stop_writing();
}
static void text_destroy(struct wl_listener *li, void *data) {
	struct text *t = wl_container_of(li, t, destroy);
	if (t == S.writing) stop_writing();
	wl_list_remove(&t->enable.link);
	wl_list_remove(&t->commit.link);
	wl_list_remove(&t->disable.link);
	wl_list_remove(&t->destroy.link);
	wl_list_remove(&t->link);
	free(t);
}
static void new_text(struct wl_listener *li, void *data) {
	struct text *t = calloc(1, sizeof(*t));
	t->in = data;
	wl_list_insert(&S.texts, &t->link);
	LISTEN(&t->in->events.enable, t->enable, text_enable);
	LISTEN(&t->in->events.commit, t->commit, text_commit);
	LISTEN(&t->in->events.disable, t->disable, text_disable);
	LISTEN(&t->in->events.destroy, t->destroy, text_destroy);
	words_go_to(S.seat->keyboard_state.focused_surface);
}
/* The list of words stands under the cursor, or above it at the lower edge, whole on its monitor. The field may be anywhere:
 * its window moves, is hidden or in the overview, so this is looked at before each picture. */
struct field { const struct wlr_surface *surface; int x, y; bool seen; };
static void find_field(struct wlr_scene_buffer *b, int x, int y, void *data) {
	struct field *f = data;
	struct wlr_scene_surface *part = wlr_scene_surface_try_from_buffer(b);
	if (part && part->surface == f->surface) { f->x = x; f->y = y; f->seen = true; }
}
static void place_lists(void) {
	struct list *l;
	bool any = false;
	wl_list_for_each(l, &S.lists, link) any |= l->popup->surface->mapped || l->tree->node.enabled;
	if (!any) return;
	struct field f = { .surface = S.writing ? S.writing->in->focused_surface : NULL };
	struct wlr_box room;
	for (int i = 0; f.surface && i < TREES; i++)
		if (S.trees[i]->node.enabled) wlr_scene_node_for_each_buffer(&S.trees[i]->node, find_field, &f);
	const struct wlr_box *at = f.seen ? &S.writing->in->current.cursor_rectangle : NULL;
	bool on = f.seen && room_at(f.x + at->x, f.y + at->y + at->height / 2, true, &room);
	wl_list_for_each(l, &S.lists, link) {
		const struct wlr_surface *words = l->popup->surface;
		wlr_scene_node_set_enabled(&l->tree->node, on && words->mapped);
		if (!on || !words->mapped) continue;
		int w = words->current.width, h = words->current.height, x = f.x + at->x, y = f.y + at->y + at->height;
		if (y + h > room.y + room.height) y = f.y + at->y - h;
		if (x + w > room.x + room.width) x = room.x + room.width - w;
		if (x < room.x) x = room.x;
		if (y < room.y) y = room.y;
		wlr_scene_node_set_position(&l->tree->node, x, y);
	}
}
static void list_map(struct wl_listener *li, void *data) { place_lists(); }
static void list_unmap(struct wl_listener *li, void *data) { place_lists(); }
static void list_destroy(struct wl_listener *li, void *data) {
	struct list *l = wl_container_of(li, l, destroy);
	wl_list_remove(&l->map.link);
	wl_list_remove(&l->unmap.link);
	wl_list_remove(&l->destroy.link);
	wl_list_remove(&l->link);
	wlr_scene_node_destroy(&l->tree->node);
	free(l);
}
static void new_list(struct wl_listener *li, void *data) {
	struct list *l = calloc(1, sizeof(*l));
	l->popup = data;
	l->tree = wlr_scene_subsurface_tree_create(S.over, l->popup->surface);
	wl_list_insert(&S.lists, &l->link);
	LISTEN(&l->popup->surface->events.map, l->map, list_map);
	LISTEN(&l->popup->surface->events.unmap, l->unmap, list_unmap);
	LISTEN(&l->popup->events.destroy, l->destroy, list_destroy);
	place_lists();
}
static void engine_commit(struct wl_listener *li, void *data) {     /* its words, those not chosen yet too */
	const struct wlr_input_method_v2_state *now = &S.engine->current;
	S.silent = 0;
	if (!S.writing) return;
	struct wlr_text_input_v3 *in = S.writing->in;
	if (now->preedit.text)
		wlr_text_input_v3_send_preedit_string(in, now->preedit.text, now->preedit.cursor_begin, now->preedit.cursor_end);
	if (now->delete.before_length || now->delete.after_length)
		wlr_text_input_v3_send_delete_surrounding_text(in, now->delete.before_length, now->delete.after_length);
	if (now->commit_text) wlr_text_input_v3_send_commit_string(in, now->commit_text);
	wlr_text_input_v3_send_done(in);
}
static void keys_back(struct wlr_keyboard *kb) {        /* from the engine to the program: Shift may be down */
	if (!kb) return;
	wlr_seat_set_keyboard(S.seat, kb);
	wlr_seat_keyboard_notify_modifiers(S.seat, &kb->modifiers);
}
static void engine_free(struct wl_listener *li, void *data) {
	wl_list_remove(&S.engine_free.link);
	keys_back(S.engine->keyboard_grab->keyboard);
}
/* wtype and the like bring a map with only the letters of their own words. Those are written already; and IBus keeps the
 * first map that it gets for good, so with such a one it would know no key any more. */
static bool whole(struct wlr_keyboard *kb) {
	return kb && kb->keymap && xkb_keymap_key_by_name(kb->keymap, "AD01") != XKB_KEYCODE_INVALID;    /* the key of Q */
}
static void engine_grab(struct wl_listener *li, void *data) {
	struct wlr_input_method_keyboard_grab_v2 *grab = data;
	LISTEN(&grab->events.destroy, S.engine_free, engine_free);
	struct wlr_keyboard *kb = wlr_seat_get_keyboard(S.seat);
	if (whole(kb)) wlr_input_method_keyboard_grab_v2_set_keyboard(grab, kb);
}
static void engine_gone(struct wl_listener *li, void *data) {
	S.writing = NULL;
	S.engine = NULL;
	S.writes = 0;
	wl_list_remove(&S.engine_commit.link);
	wl_list_remove(&S.engine_grab.link);
	wl_list_remove(&S.engine_list.link);
	wl_list_remove(&S.engine_gone.link);
	words_go_to(NULL);              /* what was not chosen yet goes with it */
	S.cb("engine", 0, 0, 0, 0, 0, NULL);
}
static void new_engine(struct wl_listener *li, void *data) {
	struct wlr_input_method_v2 *engine = data;
	if (S.engine) { wlr_input_method_v2_send_unavailable(engine); return; }         /* one at a time */
	S.engine = engine;
	S.unread = 0;
	memset(S.engines, 0, sizeof(S.engines));
	S.writes = S.silent = 0;
	LISTEN(&engine->events.commit, S.engine_commit, engine_commit);
	LISTEN(&engine->events.grab_keyboard, S.engine_grab, engine_grab);
	LISTEN(&engine->events.new_popup_surface, S.engine_list, new_list);
	LISTEN(&engine->events.destroy, S.engine_gone, engine_gone);
	S.cb("engine", 0, 1, 0, 0, 0, NULL);
}
/* An engine that hangs must not take the keyboard with it. What it did not read stays in its socket: looked at ten times a
 * second from a key on, until it has read everything. Never empty for a second: the keys go to the program until it is. */
static int engine_reads(void *data) {
	int left = 0;
	if (!S.engine) return 0;
	if (ioctl(wl_client_get_fd(wl_resource_get_client(S.engine->resource)), TIOCOUTQ, &left) || !left) {
		S.unread = 0;
		return 0;
	}
	if (++S.unread == HANGS) {
		if (S.engine->keyboard_grab) keys_back(S.engine->keyboard_grab->keyboard);
		S.cb("engine", 0, 1, 1, 0, 0, NULL);
	}
	wl_event_source_timer_update(S.engine_clock, 100);
	return 0;
}
/* The engine has the keyboard, and this is not a key that it passes on itself. */
static struct wlr_input_method_keyboard_grab_v2 *engine_for(struct keyboard *k) {
	if (!S.writing || !S.engine || !S.engine->keyboard_grab || !whole(k->kb)) return NULL;
	return k->from == wl_resource_get_client(S.engine->resource) || S.unread >= HANGS ? NULL : S.engine->keyboard_grab;
}
static bool engine_takes(struct keyboard *k, const struct wlr_keyboard_key_event *e) {
	struct wlr_input_method_keyboard_grab_v2 *grab = engine_for(k);
	if (!grab || e->keycode / 8 >= sizeof(S.engines)) return false;
	uint8_t *had = &S.engines[e->keycode / 8], bit = 1 << e->keycode % 8;
	if (e->state == WL_KEYBOARD_KEY_STATE_PRESSED) *had |= bit;
	else if (!(*had & bit)) return false;           /* the program saw it go down, so it sees it come up */
	else *had &= ~bit;
	/* It reads the keys, but what is behind it (IBus's daemon, Mozc) may hang: each key brings a word, or comes back. It
	 * may take a second or two for its first word. */
	if (e->state == WL_KEYBOARD_KEY_STATE_PRESSED) {
		if (!S.silent++) S.silent_since = e->time_msec;
		else if (S.silent > 3 && e->time_msec - S.silent_since > 3000) {
			S.silent = 0;
			*had &= ~bit;
			S.cb("engine", 0, 1, 1, 0, 0, NULL);
			return false;
		}
	}
	wlr_input_method_keyboard_grab_v2_set_keyboard(grab, k->kb);
	wlr_input_method_keyboard_grab_v2_send_key(grab, e->time_msec, e->keycode, e->state);
	if (!S.unread) wl_event_source_timer_update(S.engine_clock, 100);
	return true;
}

/* ---- keyboard ---- */
/* an app may ask for every key, Soul's own too (a remote desktop, a virtual machine, a Soul inside this one) */
static void new_inhibitor(struct wl_listener *li, void *data) { wlr_keyboard_shortcuts_inhibitor_v1_activate(data); }
static bool inhibited(void) {
	struct wlr_keyboard_shortcuts_inhibitor_v1 *i;
	wl_list_for_each(i, &S.inhibit->inhibitors, link)
		if (i->surface == S.seat->keyboard_state.focused_surface) return true;
	return false;
}
static void key_key(struct wl_listener *li, void *data) {
	struct keyboard *k = wl_container_of(li, k, key);
	struct wlr_keyboard_key_event *e = data;
	const xkb_keysym_t *syms;
	int n = xkb_state_key_get_syms(k->kb->xkb_state, e->keycode + 8, &syms), taken = 0;
	if (k->from && S.engine && k->from == wl_resource_get_client(S.engine->resource)) S.silent = 0;
	bool pressed = e->state == WL_KEYBOARD_KEY_STATE_PRESSED;
#if WLR_HAS_SESSION
	/* Ctrl+Alt+F1 to F12: the kernel leaves them to us while we own the keyboard, so no app and no lock may stop them */
	for (int i = 0; S.session && i < n; i++)
		if (syms[i] >= XKB_KEY_XF86Switch_VT_1 && syms[i] <= XKB_KEY_XF86Switch_VT_12) {
			if (pressed) wlr_session_change_vt(S.session, syms[i] - XKB_KEY_XF86Switch_VT_1 + 1);
			return;
		}
#endif
	if (S.seat->drag && pressed && n > 0 && syms[0] == XKB_KEY_Escape) {
		end_drag();
		return;
	}
	if (!inhibited() && !(k->from && S.engine && k->from == wl_resource_get_client(S.engine->resource))) {
		/* Super alone is a key of its own: it counts when it is let go and nothing else was touched. */
		if (n > 0 && (syms[0] == XKB_KEY_Super_L || syms[0] == XKB_KEY_Super_R)) {
			if (pressed) S.tap = true;
			else if (S.tap) S.cb("key", 0, 0, XKB_KEY_Super_L, 0, 0, NULL);
			return;         /* apps see it as a modifier only */
		}
		S.tap = false;
		for (int i = 0; pressed && i < n; i++)
			taken |= S.cb("key", 0, wlr_keyboard_get_modifiers(k->kb), syms[i], 0, 0, NULL);
	}
	if (taken || engine_takes(k, e)) return;
	wlr_seat_set_keyboard(S.seat, k->kb);
	wlr_seat_keyboard_notify_key(S.seat, e->time_msec, e->keycode, e->state);
}
static void key_mods(struct wl_listener *li, void *data) {
	struct keyboard *k = wl_container_of(li, k, mods);
	struct wlr_input_method_keyboard_grab_v2 *grab = engine_for(k);
	if (grab) {
		wlr_input_method_keyboard_grab_v2_set_keyboard(grab, k->kb);
		wlr_input_method_keyboard_grab_v2_send_modifiers(grab, &k->kb->modifiers);
		return;
	}
	wlr_seat_set_keyboard(S.seat, k->kb);
	wlr_seat_keyboard_notify_modifiers(S.seat, &k->kb->modifiers);
}
static void key_destroy(struct wl_listener *li, void *data) {
	struct keyboard *k = wl_container_of(li, k, destroy);
	wl_list_remove(&k->key.link);
	wl_list_remove(&k->mods.link);
	wl_list_remove(&k->destroy.link);
	/* We tell programs that there is a keyboard, so there must be one: without its keymap Chromium crashes. */
	struct wlr_keyboard *now = wlr_seat_get_keyboard(S.seat);
	if (!now || now == k->kb) wlr_seat_set_keyboard(S.seat, &S.plain);
	free(k);
}
static void add_keyboard(struct wlr_keyboard *kb, struct wl_client *from) {
	struct keyboard *k = calloc(1, sizeof(*k));
	k->kb = kb;
	k->from = from;
	LISTEN(&kb->events.key, k->key, key_key);
	LISTEN(&kb->events.modifiers, k->mods, key_mods);
	LISTEN(&kb->base.events.destroy, k->destroy, key_destroy);
	if (kb->keymap) wlr_seat_set_keyboard(S.seat, kb);     /* a program's own has none yet: with its first key */
}
static void plain_keymap(struct wlr_keyboard *kb) {
	struct xkb_context *ctx = xkb_context_new(XKB_CONTEXT_NO_FLAGS);
	struct xkb_keymap *map = xkb_keymap_new_from_names(ctx, NULL, XKB_KEYMAP_COMPILE_NO_FLAGS);
	wlr_keyboard_set_keymap(kb, map);
	wlr_keyboard_set_repeat_info(kb, 25, 600);
	xkb_keymap_unref(map);
	xkb_context_unref(ctx);
}
static void new_input(struct wl_listener *li, void *data) {
	struct wlr_input_device *dev = data;
	if (dev->type == WLR_INPUT_DEVICE_KEYBOARD) {
		struct wlr_keyboard *kb = wlr_keyboard_from_input_device(dev);
		plain_keymap(kb);
		add_keyboard(kb, NULL);
	} else if (dev->type == WLR_INPUT_DEVICE_POINTER) {
		wlr_cursor_attach_input_device(S.cursor, dev);
	}
}
static void new_vkbd(struct wl_listener *li, void *data) {
	struct wlr_virtual_keyboard_v1 *v = data;
	wlr_keyboard_set_repeat_info(&v->keyboard, 25, 600);
	add_keyboard(&v->keyboard, wl_resource_get_client(v->resource));
}

static void new_vptr(struct wl_listener *li, void *data) {
	struct wlr_virtual_pointer_v1_new_pointer_event *e = data;
	wlr_cursor_attach_input_device(S.cursor, &e->new_pointer->pointer.base);
}

/* ---- Soul's own window, when it runs inside another desktop ----
 * wlroots could make this window, but would not let us minimize, maximize or move it, and GNOME
 * gives a window no title bar. So it is ours: Soul draws the bar, and asks the desktop outside. */

static void host_ping(void *data, struct xdg_wm_base *shell, uint32_t serial) { xdg_wm_base_pong(shell, serial); }
static const struct xdg_wm_base_listener host_shell = { .ping = host_ping };

static void host_enter(void *d, struct wl_pointer *p, uint32_t serial, struct wl_surface *s, wl_fixed_t x, wl_fixed_t y) {}
static void host_leave(void *d, struct wl_pointer *p, uint32_t serial, struct wl_surface *s) {}
static void host_motion(void *d, struct wl_pointer *p, uint32_t time, wl_fixed_t x, wl_fixed_t y) {}
static void host_button(void *d, struct wl_pointer *p, uint32_t serial, uint32_t time, uint32_t button, uint32_t state) {
	if (state == WL_POINTER_BUTTON_STATE_PRESSED) H.serial = serial;
}
static void host_axis(void *d, struct wl_pointer *p, uint32_t time, uint32_t axis, wl_fixed_t value) {}
static const struct wl_pointer_listener host_pointer = {
	.enter = host_enter, .leave = host_leave, .motion = host_motion, .button = host_button, .axis = host_axis,
};
static void host_caps(void *data, struct wl_seat *seat, uint32_t caps) {
	if (!(caps & WL_SEAT_CAPABILITY_POINTER) || H.pointer) return;
	H.pointer = wl_seat_get_pointer(seat);
	wl_pointer_add_listener(H.pointer, &host_pointer, NULL);
}
static const struct wl_seat_listener host_seat = { .capabilities = host_caps };

static void host_global(void *data, struct wl_registry *reg, uint32_t name, const char *is, uint32_t version) {
	if (!strcmp(is, wl_compositor_interface.name)) H.compositor = wl_registry_bind(reg, name, &wl_compositor_interface, 4);
	else if (!strcmp(is, xdg_wm_base_interface.name)) {
		H.shell = wl_registry_bind(reg, name, &xdg_wm_base_interface, 1);
		xdg_wm_base_add_listener(H.shell, &host_shell, NULL);
	} else if (!strcmp(is, wl_seat_interface.name) && !H.seat) {
		H.seat = wl_registry_bind(reg, name, &wl_seat_interface, 1);
		wl_seat_add_listener(H.seat, &host_seat, NULL);
	} else if (!strcmp(is, zwp_keyboard_shortcuts_inhibit_manager_v1_interface.name))
		H.inhibit = wl_registry_bind(reg, name, &zwp_keyboard_shortcuts_inhibit_manager_v1_interface, 1);
}
static void host_global_gone(void *data, struct wl_registry *reg, uint32_t name) {}
static const struct wl_registry_listener host_registry = { .global = host_global, .global_remove = host_global_gone };

static void host_configure_top(void *data, struct xdg_toplevel *top, int32_t w, int32_t h, struct wl_array *states) {
	bool was = H.maximized || H.fullscreen;
	H.maximized = H.fullscreen = false;
	uint32_t *s;
	wl_array_for_each(s, states) {
		if (*s == XDG_TOPLEVEL_STATE_MAXIMIZED) H.maximized = true;
		if (*s == XDG_TOPLEVEL_STATE_FULLSCREEN) H.fullscreen = true;
	}
	bool fills = H.maximized || H.fullscreen;
	if (w > 0 && h > 0) { H.width = w; H.height = h; }
	else if (was && !fills) { H.width = H.normal_w; H.height = H.normal_h; }   /* 0: the size is ours to choose */
	if (!fills) { H.normal_w = H.width; H.normal_h = H.height; }
}
static void host_close(void *data, struct xdg_toplevel *top) { S.cb("output_gone", 0, 0, 0, 0, 0, NULL); }
static const struct xdg_toplevel_listener host_top = { .configure = host_configure_top, .close = host_close };

static void host_resize(void) {
	if (H.out->width == H.width && H.out->height == H.height) return;
	struct wlr_output_state st;
	wlr_output_state_init(&st);
	wlr_output_state_set_custom_mode(&st, H.width, H.height, 0);
	wlr_output_send_request_state(H.out, &st);
	wlr_output_state_finish(&st);
}
static void host_configure(void *data, struct xdg_surface *xdg, uint32_t serial) {
	xdg_surface_ack_configure(xdg, serial);
	H.configured = true;
	if (!H.out) return;
	host_resize();
	wl_surface_commit(H.surface);
	S.cb("host", 0, H.maximized, H.fullscreen, 0, 0, NULL);
}
static const struct xdg_surface_listener host_xdg = { .configure = host_configure };

static void find_wl(struct wlr_backend *b, void *data) { if (wlr_backend_is_wl(b)) *(struct wlr_backend **)data = b; }

/* the desktop outside may ask its user first, and may take the keys back: "grab" says how it is */
static void host_grabbed(void *data, struct zwp_keyboard_shortcuts_inhibitor_v1 *i) { S.cb("grab", 0, 1, 0, 0, 0, NULL); }
static void host_let_go(void *data, struct zwp_keyboard_shortcuts_inhibitor_v1 *i) { S.cb("grab", 0, 0, 0, 0, 0, NULL); }
static const struct zwp_keyboard_shortcuts_inhibitor_v1_listener host_inhibitor = {
	.active = host_grabbed, .inactive = host_let_go,
};

/* true: there is a window, or none is wanted */
static bool host_start(const char *title) {
	struct wlr_backend *wl = wlr_backend_is_wl(S.backend) ? S.backend : NULL;
	if (!wl && wlr_backend_is_multi(S.backend)) wlr_multi_for_each_backend(S.backend, find_wl, &wl);
	if (!wl) return true;
	H.display = wlr_wl_backend_get_remote_display(wl);
	const char *size = getenv("SOUL_SIZE");
	if (!size || sscanf(size, "%dx%d", &H.width, &H.height) != 2 || H.width < 480 || H.height < 320) {
		H.width = 1280;
		H.height = 720;
	}
	H.normal_w = H.width;
	H.normal_h = H.height;
	wl_registry_add_listener(wl_display_get_registry(H.display), &host_registry, NULL);
	wl_display_roundtrip(H.display);
	if (!H.compositor || !H.shell) return false;
	H.surface = wl_compositor_create_surface(H.compositor);
	H.xdg = xdg_wm_base_get_xdg_surface(H.shell, H.surface);
	xdg_surface_add_listener(H.xdg, &host_xdg, NULL);
	H.top = xdg_surface_get_toplevel(H.xdg);
	xdg_toplevel_add_listener(H.top, &host_top, NULL);
	xdg_toplevel_set_title(H.top, title);
	xdg_toplevel_set_app_id(H.top, "soul");
	xdg_toplevel_set_min_size(H.top, 480, 320);
	wl_surface_commit(H.surface);
	while (!H.configured) if (wl_display_roundtrip(H.display) < 0) return false;
	if (!(H.out = wlr_wl_output_create_from_surface(wl, H.surface))) return false;
	host_resize();
	S.cb("host", 0, H.maximized, H.fullscreen, 0, 0, NULL);
	return true;
}

/* ---- what Python calls ---- */
/* Soul's own window: 'm'inimize, ma'x'imize or back, 'f'ull screen or back, move by the 'g'rabbed title bar,
 * 'k'eep all keys or give them back */
void soul_host(int what) {
	if (!H.top) return;
	switch (what) {
	case 'm': xdg_toplevel_set_minimized(H.top); break;
	case 'x': (H.maximized ? xdg_toplevel_unset_maximized : xdg_toplevel_set_maximized)(H.top); break;
	case 'f': if (H.fullscreen) xdg_toplevel_unset_fullscreen(H.top); else xdg_toplevel_set_fullscreen(H.top, NULL); break;
	case 'k':
		if (H.inhibitor) {
			zwp_keyboard_shortcuts_inhibitor_v1_destroy(H.inhibitor);
			H.inhibitor = NULL;
			S.cb("grab", 0, 0, 0, 0, 0, NULL);
		} else if (H.inhibit && H.seat) {
			H.inhibitor = zwp_keyboard_shortcuts_inhibit_manager_v1_inhibit_shortcuts(H.inhibit, H.surface, H.seat);
			zwp_keyboard_shortcuts_inhibitor_v1_add_listener(H.inhibitor, &host_inhibitor, NULL);
		}
		break;
	case 'g':
		if (!H.seat) break;
		press(now_ms(), 0x110, WL_POINTER_BUTTON_STATE_RELEASED);   /* the desktop outside keeps the real one */
		wlr_seat_pointer_notify_frame(S.seat);
		xdg_toplevel_move(H.top, H.seat, H.serial);
	}
	wl_display_flush(H.display);
}
static void show_trees(void) {
	for (int i = 0; i < TREES; i++) {
		bool on = i == OVERVIEW ? S.overview : i == WINDOWS || i == FULL ? !S.overview : i != LOCK;
		wlr_scene_node_set_enabled(&S.trees[i]->node, S.locked ? i == LOCK : on);
	}
}
/* The overview: 1 clears it and shows it instead of the windows, 0 brings them back. */
void soul_overview(int on) {
	struct wlr_scene_node *n, *next;
	wl_list_for_each_safe(n, next, &S.trees[OVERVIEW]->children, link) wlr_scene_node_destroy(n);
	S.overview = on;
	show_trees();
	if (!S.grab) pointer_moved(now_ms());
}
struct thumb { struct wlr_scene_tree *to; struct window *w; double scale; };
static void thumb_part(struct wlr_scene_buffer *b, int x, int y, void *data) {
	struct thumb *t = data;
	if (!b->buffer) return;
	int width = b->dst_width ? b->dst_width : b->buffer->width, height = b->dst_height ? b->dst_height : b->buffer->height;
	struct wlr_scene_buffer *small = wlr_scene_buffer_create(t->to, b->buffer);
	if (!small) return;
	wlr_scene_buffer_set_source_box(small, &b->src_box);
	wlr_scene_buffer_set_transform(small, b->transform);
	width = width * t->scale + 0.5;
	height = height * t->scale + 0.5;
	wlr_scene_buffer_set_dest_size(small, width > 0 ? width : 1, height > 0 ? height : 1);
	wlr_scene_node_set_position(&small->node, (x - t->w->tree->node.x) * t->scale, (y - t->w->tree->node.y) * t->scale);
}
static void thumb_rect(struct thumb *t, int x, int y, int width, int height, const float *color) {
	wlr_scene_node_set_position(&wlr_scene_rect_create(t->to, width, height, color)->node, x, y);
}
/* a window's picture as it is now, in this box; the chosen one has a frame; in its upper right corner a close button,
 * a square of this size */
static struct wlr_scene_node *thumb_in(struct wlr_scene_tree *parent, struct window *w, int x, int y, int width, int height,
		int chosen, int cross) {
	struct thumb t = { wlr_scene_tree_create(parent), w, (double)width / win_width(w) };
	t.to->node.data = w;            /* a click on it is a click on the window */
	wlr_scene_node_set_position(&t.to->node, x, y);
	if (chosen) {
		static const float light[] = { 0.86, 0.86, 0.89, 1 };
		struct wlr_scene_rect *frame = wlr_scene_rect_create(t.to, width + 10, height + 10, light);
		wlr_scene_node_set_position(&frame->node, -5, -5);
	}
	bool shown = w->tree->node.enabled;
	if (bar_of(w)) thumb_rect(&t, 0, 0, width, BAR * t.scale + 0.5, C[S.focused == w ? 0 : 1]);
	wlr_scene_node_set_enabled(&w->tree->node, true);       /* a minimized one too; its layer is hidden now */
	wlr_scene_node_for_each_buffer(&w->tree->node, thumb_part, &t);
	wlr_scene_node_set_enabled(&w->tree->node, shown);
	if (!cross) return &t.to->node;
	const float *face = C[0], *line = C[2], *ink = C[3];
	int left = width - cross, middle = cross / 2;
	thumb_rect(&t, left - 1, 0, cross + 1, cross + 1, line);
	thumb_rect(&t, left, 0, cross, cross, face);
	for (int i = 0; i < 10; i++) {
		thumb_rect(&t, left + middle - 5 + i, middle - 5 + i, 2, 1, ink);
		thumb_rect(&t, left + middle + 4 - i, middle - 5 + i, 2, 1, ink);
	}
	return &t.to->node;
}
void soul_thumb(int id, int x, int y, int width, int height, int chosen, int cross) {
	struct window *w = find(id);
	if (w && win_width(w)) thumb_in(S.trees[OVERVIEW], w, x, y, width, height, chosen, cross);
}
/* one that is dragged, above all others; id 0: none */
void soul_carry(int id, int x, int y, int width, int height) {
	static struct wlr_scene_tree *hand;
	if (!hand) hand = wlr_scene_tree_create(S.trees[OVERLAY]);
	struct wlr_scene_node *n, *next;
	wl_list_for_each_safe(n, next, &hand->children, link) wlr_scene_node_destroy(n);
	wlr_scene_node_raise_to_top(&hand->node);
	struct window *w = find(id);
	if (w && win_width(w)) thumb_in(hand, w, x, y, width, height, 0, 0);
}
/* a picture that Python drew, in the overview, above what is there already */
void soul_overview_picture(int x, int y, const void *pixels, int width, int height) {
	struct wlr_buffer *b = picture(pixels, width, height);
	struct wlr_scene_buffer *shown = wlr_scene_buffer_create(S.trees[OVERVIEW], b);
	wlr_buffer_drop(b);
	if (shown) wlr_scene_node_set_position(&shown->node, x, y);
}
static void end_popups(struct wl_list *popups) {
	struct wlr_xdg_popup *p, *next;
	wl_list_for_each_safe(p, next, popups, link) wlr_xdg_popup_destroy(p);
}
/* Locked: nothing is shown, clicked or typed into but the lock's own surface (a layer named soul-lock, made after this). */
void soul_lock(int on) {
	if (on) {               /* an open menu holds the keyboard: it must go */
		struct window *w;
		struct layer *l;
		wl_list_for_each(w, &S.windows, link) if (w->top) end_popups(&w->top->base->popups);
		wl_list_for_each(l, &S.layers, link) end_popups(&l->surface->popups);
	}
	if (on) end_drag();
	S.locked = on;
	S.grab = 0;
	show_trees();
	give_keyboard();
	wlr_seat_pointer_clear_focus(S.seat);
	pointer_moved(now_ms());
}
/* returns the fd that asyncio watches, or -1; socket: its Wayland name, or NULL for a free one */
int soul_start(soul_cb cb, const char *process, const char *name) {
#ifdef __linux__
	prctl(PR_SET_NAME, process);   /* how the login server knows the desktop from a nested one */
#endif
	wlr_log_init(WLR_ERROR, NULL);
	S.cb = cb;
	wl_list_init(&S.windows);
	wl_list_init(&S.layers);
	S.display = wl_display_create();
	S.loop = wl_display_get_event_loop(S.display);
	if (!(S.backend = wlr_backend_autocreate(S.loop, &S.session))) return -1;
	if (!(S.renderer = wlr_renderer_autocreate(S.backend))) return -1;
	wlr_renderer_init_wl_display(S.renderer, S.display);
	if (!(S.allocator = wlr_allocator_autocreate(S.backend, S.renderer))) return -1;
	struct wlr_compositor *compositor = wlr_compositor_create(S.display, 5, S.renderer);
	wlr_subcompositor_create(S.display);
	wlr_data_device_manager_create(S.display);
	wlr_primary_selection_v1_device_manager_create(S.display);
	wlr_data_control_manager_v1_create(S.display);
	wlr_ext_data_control_manager_v1_create(S.display, 1);
	wlr_viewporter_create(S.display);
	S.screencopy = wlr_screencopy_manager_v1_create(S.display);
	wl_list_init(&S.captures);
	LISTEN(&wlr_ext_image_copy_capture_manager_v1_create(S.display, 1)->events.new_session, S.new_capture, new_capture);
	wlr_ext_output_image_capture_source_manager_v1_create(S.display, 1);
	S.inhibit = wlr_keyboard_shortcuts_inhibit_v1_create(S.display);
	LISTEN(&S.inhibit->events.new_inhibitor, S.new_inhibitor, new_inhibitor);
	S.decorations = wlr_xdg_decoration_manager_v1_create(S.display);
	LISTEN(&S.decorations->events.new_toplevel_decoration, S.new_decoration, new_decoration);
	S.kde_decorations = wlr_server_decoration_manager_create(S.display);
	S.new_client.notify = new_client;
	wl_display_add_client_created_listener(S.display, &S.new_client);
	LISTEN(&S.kde_decorations->events.new_decoration, S.new_kde_decoration, new_kde_decoration);
	wl_global_create(S.display, &gtk_shell1_interface, 1, NULL, gtk_bind);
	S.outputs = wlr_output_manager_v1_create(S.display);
	LISTEN(&S.outputs->events.apply, S.outputs_apply, outputs_apply);
	LISTEN(&S.outputs->events.test, S.outputs_test, outputs_test);
	S.layout = wlr_output_layout_create(S.display);
	wlr_xdg_output_manager_v1_create(S.display, S.layout);
	S.scene = wlr_scene_create();
	S.scene_layout = wlr_scene_attach_output_layout(S.scene, S.layout);
	for (int i = 0; i < TREES; i++) S.trees[i] = wlr_scene_tree_create(&S.scene->tree);
	S.signs = wlr_scene_tree_create(&S.scene->tree);
	S.dragged = wlr_scene_tree_create(&S.scene->tree);
	wlr_scene_node_place_below(&S.dragged->node, &S.trees[LOCK]->node);
	S.over = wlr_scene_tree_create(&S.scene->tree);
	wlr_scene_node_place_below(&S.over->node, &S.trees[LOCK]->node);
	wl_list_init(&S.lists);
	LISTEN(&S.layout->events.change, S.layout_change, layout_changed);
	show_trees();

	S.cursor = wlr_cursor_create();
	wlr_cursor_attach_output_layout(S.cursor, S.layout);
	S.xcursor = wlr_xcursor_manager_create(NULL, 24);
	S.seat = wlr_seat_create(S.display, "seat0");
	wlr_seat_set_capabilities(S.seat, WL_SEAT_CAPABILITY_POINTER | WL_SEAT_CAPABILITY_KEYBOARD);
	static const struct wlr_keyboard_impl plain = { .name = "soul-plain" };
	wlr_keyboard_init(&S.plain, &plain, "soul-plain");
	plain_keymap(&S.plain);
	wlr_seat_set_keyboard(S.seat, &S.plain);

	struct wlr_xdg_shell *shell = wlr_xdg_shell_create(S.display, 3);
	struct wlr_layer_shell_v1 *layers = wlr_layer_shell_v1_create(S.display, 4);
	struct wlr_virtual_keyboard_manager_v1 *vk = wlr_virtual_keyboard_manager_v1_create(S.display);
	LISTEN(&S.backend->events.new_output, S.new_output, new_output);
	LISTEN(&S.backend->events.new_input, S.new_input, new_input);
	LISTEN(&shell->events.new_toplevel, S.new_top, new_top);
	LISTEN(&shell->events.new_popup, S.new_popup, new_popup);
	LISTEN(&layers->events.new_surface, S.new_layer, new_layer);
	struct wlr_virtual_pointer_manager_v1 *vp = wlr_virtual_pointer_manager_v1_create(S.display);
	LISTEN(&vp->events.new_virtual_pointer, S.new_vptr, new_vptr);
	LISTEN(&vk->events.new_virtual_keyboard, S.new_vkbd, new_vkbd);
	LISTEN(&S.cursor->events.motion, S.motion, on_motion);
	LISTEN(&S.cursor->events.motion_absolute, S.motion_abs, on_motion_abs);
	LISTEN(&S.cursor->events.button, S.button, on_button);
	LISTEN(&S.cursor->events.axis, S.axis, on_axis);
	LISTEN(&S.cursor->events.frame, S.frame, on_frame);
	LISTEN(&S.seat->events.request_set_cursor, S.set_cursor, on_set_cursor);
	wl_list_init(&S.texts);
	S.engine_clock = wl_event_loop_add_timer(S.loop, engine_reads, NULL);
	LISTEN(&wlr_text_input_manager_v3_create(S.display)->events.new_text_input, S.new_text, new_text);
	LISTEN(&wlr_input_method_manager_v2_create(S.display)->events.new_input_method, S.new_engine, new_engine);
	LISTEN(&S.seat->keyboard_state.events.focus_change, S.focus_change, focus_changed);
	LISTEN(&S.seat->events.request_set_selection, S.set_selection, on_set_selection);
	LISTEN(&S.seat->events.request_start_drag, S.ask_drag, ask_drag);
	LISTEN(&S.seat->events.start_drag, S.drag_start, drag_started);

	LISTEN(&S.seat->events.request_set_primary_selection, S.set_primary, on_set_primary);

	const char *socket = name;
	if (!name) socket = wl_display_add_socket_auto(S.display);
	else if (wl_display_add_socket(S.display, name) != 0) return -1;
	if (!socket || !wlr_backend_start(S.backend)) return -1;
	if (!host_start(process)) return -1;
	x_start(compositor);
	S.cb("socket", 0, 0, 0, 0, 0, socket);
	return wl_event_loop_get_fd(S.loop);
}
void soul_dispatch(void) {   /* never waits: asyncio does the waiting */
	wl_event_loop_dispatch(S.loop, 0);
	wl_display_flush_clients(S.display);
}
void soul_move(int id, int x, int y) {
	struct window *w = find(id);
	if (!w) return;
	wlr_scene_node_set_position(&w->tree->node, x, y);
	if (w->x) x_place(w, w->x->width, w->x->height);
}
void soul_size(int id, int width, int height) {
	struct window *w = find(id);
	if (!w) return;
	if (width < 1) width = 1;                       /* wlroots ends the program at a size below 0 */
	height = height > bar_of(w) ? height - bar_of(w) : 1;
	if (w->x) x_place(w, width, height);
	else wlr_xdg_toplevel_set_size(w->top, width, height);
	w->owed = 4;
	draw_hidden(w);
}
void soul_maximize(int id, int on) {
	struct window *w = find(id);
	if (!w) return;
	w->maximized = on;
	if (w->x) wlr_xwayland_surface_set_maximized(w->x, on, on);
	else wlr_xdg_toplevel_set_maximized(w->top, on);
}
void soul_fullscreen(int id, int on) {
	struct window *w = find(id);
	if (!w) return;
	wlr_scene_node_reparent(&w->tree->node, S.trees[on ? FULL : WINDOWS]);
	w->fullscreen = on;             /* Python gives it its size next */
	if (w->x) wlr_xwayland_surface_set_fullscreen(w->x, on);
	else wlr_xdg_toplevel_set_fullscreen(w->top, on);
	bar_draw(w);
}
void soul_show(int id, int on) {
	struct window *w = find(id);
	if (!w) return;
	wlr_scene_node_set_enabled(&w->tree->node, on);
	if (w->x) wlr_xwayland_surface_set_minimized(w->x, !on);
	draw_hidden(w);                 /* its new size may have come just before */
}
void soul_unfocus(void) {
	struct window *was = S.focused;
	S.focused = NULL;
	if (was) activate(was, false);
	give_keyboard();
}
void soul_geometry(int id, int *box) {
	struct window *w = find(id);
	if (!w) return;
	box[0] = w->tree->node.x;
	box[1] = w->tree->node.y;
	box[2] = win_width(w);
	box[3] = win_height(w);
}
void soul_focus(int id) {
	struct window *w = find(id);
	if (!w) return;
	struct window *was = S.focused;
	S.focused = w;
	if (was && was != w) activate(was, false);
	wlr_scene_node_raise_to_top(&w->tree->node);
	activate(w, true);
	give_keyboard();
}
void soul_close(int id) {
	struct window *w = find(id);
	if (w) close_window(w);
}
/* What Python draws for the title bars: the three buttons (three rows: active, not active, under the pointer), and the
 * words of a window (two rows). Each row is as high as a bar. */
void soul_buttons(const void *pixels, int width, int height) {
	keep_picture(&S.buttons, picture(pixels, width, height));
	struct window *w;
	wl_list_for_each(w, &S.windows, link) bar_draw(w);
}
int soul_has_bar(int id) { struct window *w = find(id); return w && w->bar; }
void soul_words(int id, const void *pixels, int width, int height) {
	struct window *w = find(id);
	if (!w) return;
	keep_picture(&w->words, picture(pixels, width, height));
	bar_draw(w);
}
/* one picture above everything but the lock, at this place; no width: none. While it is there, each motion is told. */
void soul_picture(int x, int y, const void *pixels, int width, int height) {
	static struct wlr_scene_buffer *shown;
	if (shown) wlr_scene_node_destroy(&shown->node);
	shown = NULL;
	S.follow = width > 0;
	if (!S.follow) return;
	struct wlr_buffer *b = picture(pixels, width, height);
	shown = wlr_scene_buffer_create(S.trees[OVERLAY], b);
	wlr_buffer_drop(b);
	if (shown) wlr_scene_node_set_position(&shown->node, x, y);
}
/* the sign that something records, on every monitor, above the lock too; no width: none */
void soul_sign(const void *pixels, int width, int height) {
	keep_picture(&S.sign, width > 0 ? picture(pixels, width, height) : NULL);
	place_signs();
	struct wlr_scene_node *n;
	wl_list_for_each(n, &S.signs->children, link) wlr_scene_buffer_set_buffer(wlr_scene_buffer_from_node(n), S.sign);
}
void soul_grab(int id) { S.grab = id; }   /* until the button is let go */
/* The monitors, one by one: the name, the model and the box; 0: no more. */
int soul_monitor_info(int i, char *name, char *model, int size, int *box) {
	struct wlr_output_layout_output *lo;
	wl_list_for_each(lo, &S.layout->outputs, link) {
		if (i--) continue;
		struct wlr_box b;
		wlr_output_layout_get_box(S.layout, lo->output, &b);
		snprintf(name, size, "%s", lo->output->name);
		snprintf(model, size, "%s", lo->output->model ? lo->output->model : "");
		box[0] = b.x; box[1] = b.y; box[2] = b.width; box[3] = b.height;
		return 1;
	}
	return 0;
}
void soul_monitor_place(const char *name, int x, int y) {
	struct wlr_output_layout_output *lo;
	wl_list_for_each(lo, &S.layout->outputs, link) if (!strcmp(lo->output->name, name)) {
		wlr_output_layout_add(S.layout, lo->output, x, y);
		return;
	}
}
void soul_monitor_main(const char *name) {       /* after the places */
	snprintf(main_name, sizeof(main_name), "%s", name);
	arrange();
	tell_outputs();
}
/* A screen that is only a picture, for one more monitor of a remote desktop's viewer. Its size and place come later,
 * through the output manager. */
static void find_headless(struct wlr_backend *backend, void *found) {
	if (wlr_backend_is_headless(backend)) *(struct wlr_backend **)found = backend;
}
int soul_monitor_add(void) {
	struct wlr_backend *headless = NULL;
	if (wlr_backend_is_multi(S.backend)) wlr_multi_for_each_backend(S.backend, find_headless, &headless);
	else find_headless(S.backend, &headless);
	return headless && wlr_headless_add_output(headless, 1280, 720);
}
int soul_monitor_remove(const char *name) {
	struct wlr_output_layout_output *lo;
	if (wl_list_length(&S.layout->outputs) < 2) return 0;         /* never the last one */
	wl_list_for_each(lo, &S.layout->outputs, link) if (!strcmp(lo->output->name, name)) {
		if (!wlr_output_is_headless(lo->output)) return 0;
		unplugging = true;
		wlr_output_destroy(lo->output);
		unplugging = false;
		arrange();
		S.cb("monitors", 0, 0, 0, 0, 0, NULL);
		tell_outputs();
		return 1;
	}
	return 0;
}
/* the monitor at this place, or the nearest one */
void soul_monitor(int x, int y, int *box) {
	double nx, ny;
	wlr_output_layout_closest_point(S.layout, NULL, x, y, &nx, &ny);
	struct wlr_output *out = wlr_output_layout_output_at(S.layout, nx, ny);
	if (!out) return;
	struct wlr_box b;
	wlr_output_layout_get_box(S.layout, out, &b);
	box[0] = b.x; box[1] = b.y; box[2] = b.width; box[3] = b.height;
}
void soul_point(int x, int y) {
	wlr_cursor_warp_closest(S.cursor, NULL, x, y);
	pointer_moved(now_ms());
	wlr_seat_pointer_notify_frame(S.seat);
}
void soul_button(int button, int pressed) {
	press(now_ms(), button, pressed ? WL_POINTER_BUTTON_STATE_PRESSED : WL_POINTER_BUTTON_STATE_RELEASED);
	wlr_seat_pointer_notify_frame(S.seat);
}
void soul_writes(int on) {
	S.writes = on && S.engine;
	words_go_to(S.seat->keyboard_state.focused_surface);
}
/* a key of a real keyboard, by its evdev code; the agent's keyboard is made at its first key */
void soul_key(int code, int pressed) {
	static const struct wlr_keyboard_impl impl = { .name = "soul-agent" };
	static struct wlr_keyboard *kb;
	if (!kb) {
		kb = calloc(1, sizeof(*kb));
		wlr_keyboard_init(kb, &impl, "soul-agent");
		plain_keymap(kb);
		add_keyboard(kb, NULL);
	}
	struct wlr_keyboard_key_event e = { .time_msec = now_ms(), .keycode = code, .update_state = true,
		.state = pressed ? WL_KEYBOARD_KEY_STATE_PRESSED : WL_KEYBOARD_KEY_STATE_RELEASED };
	wlr_keyboard_notify_key(kb, &e);
}
/* ---- the inspector's questions ---- */
/* pictures drawn, slow ones, changed pixels, time spent (ns), the longest lately (ns); returns 1 when the processor draws */
int soul_stats(long long *n) {
	next_second(now_ms() / 1000);
	long long all[] = { N.frames, N.slow, N.pixels, N.ns, N.worst[0] > N.worst[1] ? N.worst[0] : N.worst[1] };
	memcpy(n, all, sizeof(all));
	return wlr_renderer_is_pixman(S.renderer);
}
/* how often it had something new, its process, and 1 for X11 */
void soul_window_stats(int id, int *n) {
	struct window *w = find(id);
	if (!w) return;
	pid_t pid = 0;
	if (w->x) pid = w->x->pid;
	else wl_client_get_credentials(wl_resource_get_client(w->top->base->resource), &pid, NULL, NULL);
	n[0] = w->commits; n[1] = pid; n[2] = w->x != NULL;
}
/* the window under the pointer, or 0 and the name of Soul's own part there */
int soul_under(int *at, char *part, int size) {
	double sx, sy;
	struct wlr_surface *surface;
	struct window *w = under(&surface, &sx, &sy);
	at[0] = S.cursor->x; at[1] = S.cursor->y;
	struct wlr_layer_surface_v1 *l = surface ? wlr_layer_surface_v1_try_from_wlr_surface(wlr_surface_get_root_surface(surface)) : NULL;
	snprintf(part, size, "%s", l ? l->namespace : "");
	return l || !w ? 0 : w->id;
}
/* a frame around this box, above everything but the sign, and never clicked; no width: none */
void soul_outline(int x, int y, int width, int height) {
	static struct wlr_scene_tree *tree;
	static int is[4];
	int box[] = { x, y, width, height };
	if (!memcmp(is, box, sizeof(is))) return;
	memcpy(is, box, sizeof(is));
	if (tree) wlr_scene_node_destroy(&tree->node);
	tree = NULL;
	if (width <= 0) return;
	static const float color[] = { 1, 0.62, 0.10, 1 };
	tree = wlr_scene_tree_create(&S.scene->tree);
	wlr_scene_node_place_below(&tree->node, &S.signs->node);
	int sides[4][4] = { { 0, 0, width, 2 }, { 0, height - 2, width, 2 }, { 0, 0, 2, height }, { width - 2, 0, 2, height } };
	for (int i = 0; i < 4; i++) wlr_scene_node_set_position(
		&wlr_scene_rect_create(tree, sides[i][2], sides[i][3], color)->node, x + sides[i][0], y + sides[i][1]);
}
void soul_colours(const int *rgb) {
	for (int i = 0; i < 6; i++) for (int k = 0; k < 3; k++) C[i][k] = (rgb[i] >> (16 - 8 * k) & 255) / 255.0f;
	struct window *w;
	wl_list_for_each(w, &S.windows, link) bar_draw(w);
}
int soul_keysym(const char *name) { return xkb_keysym_from_name(name, XKB_KEYSYM_NO_FLAGS); }
void soul_stop(void) {
	if (S.xwayland) {
		wl_list_remove(&S.new_x11.link);
		wl_list_remove(&S.x11_ready.link);
		wlr_xwayland_destroy(S.xwayland);
		S.xwayland = NULL;
	}
	wl_display_destroy_clients(S.display);
}
