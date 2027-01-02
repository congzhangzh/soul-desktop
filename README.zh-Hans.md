# Soul

[English](https://github.com/congzhangzh/soul-desktop/blob/main/README.md) · [日本語](https://github.com/congzhangzh/soul-desktop/blob/main/README.ja.md) · [Français](https://github.com/congzhangzh/soul-desktop/blob/main/README.fr.md) · 简体中文

**一个小到可以通读代码、还能边用边改的 Linux 桌面。**

<table>
<tr>
<td width="50%" valign="top"><a href="https://raw.githubusercontent.com/congzhangzh/soul-desktop/demo/demo.webp"><img src="https://raw.githubusercontent.com/congzhangzh/soul-desktop/demo/demo.webp" alt="使用中的 Soul：从程序坞启动应用，用菜单栏最大化窗口，移动窗口，总览里显示所有窗口"></a><br>
<b>Soul Desktop：在你的 Linux 上</b></td>
<td width="50%" valign="top"><a href="https://github.com/congzhangzh/soul-os"><img src="https://raw.githubusercontent.com/congzhangzh/soul-os/demo/soul-os.webp" alt="GNU Hurd 上的 Soul OS：锁屏、密码、显示内核名称的终端、左右并排的两个窗口、一个网页，以及所有窗口的总览"></a><br>
<b><a href="https://github.com/congzhangzh/soul-os">Soul OS</a>：同一个桌面，运行在 GNU Hurd 上</b></td>
</tr>
</table>

*这不是效果图：本页的每段动画都由脚本从真实的 Soul 录制：在 CI 或测试容器里，Soul OS 则在虚拟机里。*

```
uvx soul-desktop run        # 在你的 Wayland 桌面上开一个窗口；关掉窗口就退出
```

[安装方法和支持的系统](#试一试)

**Soul 之书**，写给使用它的人，也写给好奇的人：怎么用，为什么这样设计，怎么运转，怎么保持活力。每次发布都有新版，PDF 格式：[English](https://github.com/congzhangzh/soul-desktop/releases/latest/download/soul-desktop.en.pdf) · [日本語](https://github.com/congzhangzh/soul-desktop/releases/latest/download/soul-desktop.ja.pdf) · [Français](https://github.com/congzhangzh/soul-desktop/releases/latest/download/soul-desktop.fr.pdf) · [简体中文](https://github.com/congzhangzh/soul-desktop/releases/latest/download/soul-desktop.zh-Hans.pdf) · [繁體中文](https://github.com/congzhangzh/soul-desktop/releases/latest/download/soul-desktop.zh-Hant.pdf)

**向别人介绍 Soul 的演示文稿**，15 页，每次发布都有新版：[English](https://github.com/congzhangzh/soul-desktop/releases/latest/download/soul-desktop.slides.en.pdf) · [日本語](https://github.com/congzhangzh/soul-desktop/releases/latest/download/soul-desktop.slides.ja.pdf) · [Français](https://github.com/congzhangzh/soul-desktop/releases/latest/download/soul-desktop.slides.fr.pdf) · [简体中文](https://github.com/congzhangzh/soul-desktop/releases/latest/download/soul-desktop.slides.zh-Hans.pdf) · [繁體中文](https://github.com/congzhangzh/soul-desktop/releases/latest/download/soul-desktop.slides.zh-Hant.pdf)

**[Soul OS](https://github.com/congzhangzh/soul-os)** 是姊妹项目：以这个桌面为中心的一整套系统，在 Linux 上成长，为 GNU Hurd 而做。[用一条命令启动你自己的 Hurd](https://github.com/congzhangzh/soul-os/blob/main/hurd/start/README.md)，或者读[它的书](https://github.com/congzhangzh/soul-os/releases/latest)。

它有程序坞、一条菜单栏、适用于大多数程序的统一标题栏、窗口平铺和多个桌面。窗口的行为写在一个 Python 文件里：保存后桌面立刻照做，已打开的窗口不会关闭。绘图和协议由 C 语言的 wlroots 负责；其余一切由 Python 决定，asyncio 是它唯一的主循环。

**Alpha 阶段。** 它为一位每天使用它的用户，以及在旁边一起工作的智能体而做，一小步一小步地前进。

## 你可能喜欢它的理由

- **上手就会。** 程序坞、菜单栏、贴边吸附的窗口、`Super` + 方向键：无论你从哪个系统来，要学的都很少。
- **它很小。** 大约 5700 行 Python，加一个 C 文件。
- **你在哪里，它就在哪里：** 在窗口里，从登录界面进入真实屏幕，或者[在远方的浏览器里](#用-freerdp-随处使用你的桌面)。
- **程序也能用它。** 一行命令就能查询窗口、点击、按键或截图，所以测试和智能体与你用的是同一个桌面。
- **它不动你的系统。** wlroots 0.20 就在软件包里，Soul 本身从不需要 root。

## 它能做什么

### 窗口占一半或四分之一

![一个窗口被拖到屏幕边缘，另一个拖到角落，边框显示它将落在哪里；然后用方向键做同样的事](https://raw.githubusercontent.com/congzhangzh/soul-desktop/demo/tiling.webp)

- 把窗口拖到左边或右边占一半，拖到角落占四分之一，拖到顶部占满屏幕。边框会显示它将落在哪里。再拖开，就恢复原来的大小。
- 或者按 `Super` + 方向键，一步一步来：左半边，再到左上四分之一，依此类推。
- `rules.py` 里的 `GAP` 是窗口周围的间距；设为 0 就没有间距。

### 标题栏

![窗口最小化后从程序坞回来，布局菜单，两个窗口并排，全屏，关闭](https://raw.githubusercontent.com/congzhangzh/soul-desktop/demo/titlebar.webp)

- 三个圆形按钮：关闭、最小化、全屏。凡是把标题栏交给桌面来画的程序，都用这同一种标题栏，X11 程序也一样。（在 Chrome 里：设置 → 外观 →“使用系统标题栏”。）
- 把指针停在第三个按钮上，会打开一个小图菜单：一半、四分之一、占满屏幕，或让最近的两个或四个窗口并排。自己画标题栏的程序，可以在菜单栏里它的菜单中找到这些小图。

### 多个桌面

![总览顶部是各个桌面：新建一个，把窗口拖上去，再用按键在它们之间切换](https://raw.githubusercontent.com/congzhangzh/soul-desktop/demo/desktops.webp)

- 总览（单独按 `Super` 键，或点程序坞的第一个按钮）用小图显示所有窗口，顶部是各个桌面。点一下就过去，点 + 新建，点 X 关闭；被关闭桌面上的窗口会移到旁边的桌面。
- 要移动窗口，把它的小图拖到某个桌面上，或者把窗口拖到屏幕侧边停一秒。
- 全屏的窗口自成一个桌面。
- 每台显示器有自己的桌面。拔掉显示器或离开远程桌面时，它们在主显示器上等着；显示器回来后，每个窗口也回到原位。

### 程序坞和菜单栏

![程序坞变小、变大，移到左边、右边，再回到底部](https://raw.githubusercontent.com/congzhangzh/soul-desktop/demo/dock.webp)

- 程序坞里是你在 GNOME 中收藏的应用；没有 GNOME 时，每一类已安装的应用各放一个。圆点表示应用正在运行；其他正在运行的应用排在右边，用一条线隔开。
- 点击应用，它就到最前面；再点一次，切换到它的下一个窗口。中键打开新窗口。右键列出它的所有窗口，还可以把应用保留在程序坞里，或从中移除。把应用拖到程序坞里的另一个位置，它就留在那里。
- 程序坞有小、中、大三种尺寸，可以放在左边、底部或右边：在圆钮的菜单里各点一下即可。
- 顶部的菜单栏有 Soul 的菜单、当前应用的菜单，还有时钟和新消息的数量。如果应用提供自己的命令，它们也在应用的菜单里，例如 Ghostty 的 New tab 和 Split right。
- 消息（通知）出现在右上角；点时钟可以打开全部消息。
- 有录制正在进行时，每台显示器的右上角都有一个圆形标志，它在所有东西之上，包括全屏窗口、菜单和锁屏。红色：有程序正在录制。灰色：只有你的远程桌面服务器在录。在菜单栏里点它，可以看到是哪些程序、录的是什么：屏幕、麦克风、声音（电脑播放的声音）或摄像头。

### 主题

![圆钮菜单里的主题列表；每换一个主题，整个桌面都变样](https://raw.githubusercontent.com/congzhangzh/soul-desktop/demo/themes.webp)

在圆钮的菜单里选择。共有四个家族：

| 家族 | 主题 |
|---|---|
| Soul 和今天的桌面 | Soul 自己的外观、macOS、GNOME |
| 微软 | DOS、Windows 3.1、95、98、2000、XP、Vista、7、8、10、11 |
| Motif | Motif、Solaris（CDE） |
| NeXTSTEP | NeXTSTEP、Window Maker |

它们都是 Soul 参照这些系统自己画的，没有复制任何东西。

同一个菜单里还有三个开关，对所有主题都有效：

- **Look**（明暗），☀ 或 ☾：每个主题都有亮的一面和暗的一面。支持这个设置的程序会立刻跟着变。
- **Night vision**（夜视）：减少整个屏幕的蓝色和绿色，适合晚上用。远程桌面上也有效。在电脑自己的屏幕上由显卡来做；少数显卡（多半是虚拟机里的）做不到。
- **Text**（文字大小），S、M、L：改变 Soul 和支持这个设置的程序（例如 GTK 程序）里文字的大小。

### 看看内部

`Super+I` 用平实的文字显示 Soul 正在做什么，并在指针下的窗口周围画一条线。圆钮菜单里的“A Soul inside this one”在窗口里打开第二个桌面，可以放心试验，不影响你自己的桌面。

![窗口移动时检查器在计数；然后在第一个 Soul 里打开第二个](https://raw.githubusercontent.com/congzhangzh/soul-desktop/demo/debug.webp)

### 改变它的行为

规则是用 Python 写的，保存后就重新加载，窗口都不会关闭。Soul 菜单里的 Preferences 会打开你自己的文件 `~/.config/soul/rules.py`。它以 Soul 的规则为基础（`soul rules` 会把它们打印出来），只需写下你改动的部分。

![在终端里给 rules.py 加一行，Soul 的菜单里马上多出一项](https://raw.githubusercontent.com/congzhangzh/soul-desktop/demo/rules.webp)

开发 Soul 本身也不需要第二个 Soul：保存代码后按 `Super+R`，或在圆钮的菜单里选 Reload。

| 你改了什么 | 怎样生效 | 你的窗口 |
|---|---|---|
| `rules.py` | 保存 | 保留 |
| 程序坞、菜单栏和标题栏、圆钮、消息、检查器 | 保存 | 保留 |
| `theme.py`：主题外观 | 保存 | 保留 |
| `compositor.py`：窗口、按键和总览的行为 | `Super+R` | 保留 |
| `core.c`：绘图和 Wayland | 重新登录 | 关闭 |

加载不了的代码什么都不会改变，还会有消息告诉你错在哪里。能加载但行为不对的代码会立刻生效，所以大的改动请先在“Soul 里的 Soul”中试。智能体用 `soul ask '{"do": "reload"}'` 做同样的事。

### 还有

- 右上角的**圆钮**管理 Soul 自己，就像虚拟机查看器里的那种：最小化、最大化、全屏、退出，以及在这个 Soul 里再开一个 Soul。
- 圆钮菜单里的 **Is all well?**，或 `soul doctor`，会检查钥匙串、屏幕共享、声音、X11 程序、文件监视和 Soul 自己的代码。每个问题都附有修复办法：点一下只会复制命令，不会自动执行任何东西。
- **屏幕共享**（OBS、视频通话）还需要一个软件包：`sudo apt install xdg-desktop-portal-wlr slurp`。
- **拖放**在程序内部和程序之间都能用，但在 X11 程序和 Wayland 程序之间还不行。
- **多台显示器：** Soul 菜单里的 Monitors… 用来选择主显示器（菜单栏和程序坞在上面），以及其他显示器的位置。
- **锁屏：** 用你的系统密码解锁，由 PAM 检查。`SOUL_LOCKED=1 soul session` 让 Soul 一启动就锁定。
- **在窗口里**运行于另一个桌面时，Soul 有自己的标题栏，圆钮也能控制那个窗口。`SOUL_SIZE=1600x900 soul run` 设定初始大小。那个桌面会先拿到 `Super` 键：圆钮里的“Take all keys”把它交给 Soul。

## 用 FreeRDP 随处使用你的桌面

Soul 有一个大家庭：我们的 [FreeRDP 套件](https://github.com/congzhangzh/rdp-release-kit)，从服务器到浏览器都是同一个 FreeRDP。其中的**会话管理器**在你登录时启动 Soul，你离开后让它继续运行；**shadow 服务器**检查你的密码并显示桌面。于是你可以在一台电脑上开始，到另一台上接着做，每个窗口都还在原来的位置。

<table>
<tr>
<td width="50%" valign="top"><a href="https://congzhangzh.github.io/freerdp-web/#web-sesman-soul"><img src="https://raw.githubusercontent.com/congzhangzh/freerdp-web/main/docs/media/web-sesman-soul.webp" alt="登录后 Soul 启动，关掉网页，再从较小的屏幕登录，还是原来的两个窗口"></a><br>
<b>会话管理器：你的桌面在等你</b></td>
<td width="50%" valign="top"><a href="https://congzhangzh.github.io/freerdp-web/#web-soul"><img src="https://raw.githubusercontent.com/congzhangzh/freerdp-web/main/docs/media/web-soul.webp" alt="浏览器里的 Soul：打开程序、打字、移动窗口、看视频"></a><br>
<b>浏览器里的 Soul，你面前的电脑什么都不用装</b></td>
</tr>
</table>

点图片看完整影片。同一个家庭也能显示 Windows 和 Mac 电脑：[全部影片和网页](https://congzhangzh.github.io/freerdp-web/)。

在你想连接的 Linux 电脑上，先装好[试一试](#试一试)里的软件包，然后：

```
sudo apt install pipewire wireplumber libxtst6       # 没有桌面的 Debian 缺少这些，服务器需要它们
uv tool install soul-desktop                         # 服务器会在 ~/.local/bin 里找 `soul`
uvx rdp-kit-server@latest install --mode headless    # 会话管理器：没有桌面在运行时，由它启动一个
uvx rdp-kit-server@latest desktop soul               # 从现在起，登录后就是 Soul
```

然后用 RDP 应用或网页连接 3388 端口，密码就是你的账户密码。在你更改设置之前，服务器只在那台电脑本机上监听：[怎样安全地连接](https://github.com/congzhangzh/freerdp-web#connect)。绝不要把这个端口开放到互联网。

## 试一试

```
uvx soul-desktop doctor     # 列出缺少的系统软件包
uvx soul-desktop run
```

`uvx` 随 [uv](https://docs.astral.sh/uv/) 一起安装。想长期使用 Soul：`uv tool install soul-desktop`，之后的命令就是 `soul`。

**它需要** Linux x86_64，glibc 2.34 或更新；还需要发行版提供的 GTK 4 及其 Python 绑定（GLib 2.80 或更新）和几个小工具：

```
# Debian 13
sudo apt install python3-gi python3-gi-cairo python3-cairo gir1.2-gtk-4.0 gir1.2-gtk4layershell-1.0 \
    libgtk4-layer-shell0 dbus-daemon dconf-cli grim wtype
```

X11 程序还需要 Xwayland：`sudo apt install xwayland`。

**Soul 能在哪些系统上运行：** x86_64 上的 Debian 13 和 testing、Ubuntu 26.04 和 26.10、Fedora 44 和 45、openSUSE Tumbleweed、Arch Linux；Debian、Ubuntu 26.04、Fedora 和 Tumbleweed 在 arm64 上也可以，但要从源码构建。不支持 Debian 12、Ubuntu 24.04、openSUSE Leap 和 Red Hat。

FreeBSD 和 riscv64 上的 Debian testing 也能用基本功能，需要从源码构建。Debian GNU/Hurd 在虚拟机里打上[补丁](https://github.com/congzhangzh/soul-os/tree/main/hurd/patches)也能运行。[全部系统，逐个版本](#支持的系统)

上面的软件包名称是 Debian 的；你的系统上缺什么，`soul doctor` 会告诉你，并给出安装命令。

## 中文、日文和韩文

Soul 使用你的发行版自带的输入法 IBus。安装你要用的语言，然后注销并重新登录一次：

```
sudo apt install ibus-libpinyin ibus-mozc ibus-hangul fonts-noto-cjk
```

| 语言 | 软件包 | 菜单栏里的标记 | 输入 | 得到 | GTK 4 | foot | Chromium |
|---|---|:-:|---|---|:-:|:-:|:-:|
| 中文 | `ibus-libpinyin` | 中 | nihao | 你好 | ✅ | ✅ | ✅ |
| 日文 | `ibus-mozc` | あ | nihongo | 日本語 | ✅ | ✅ | ✅ |
| 韩文 | `ibus-hangul` | 한 | gksrmf | 한글 | ✅ | ✅ | ✅ |

✅ 已在 Debian 13 的容器中测试；韩文需要先做一次下面两项设置。不设置的话，IBus 1.5.32 在输入韩文时会吞掉空格键，而且要按过 `Shift+Space` 才开始输入韩文：

```
dconf write /org/freedesktop/ibus/engine/hangul/use-event-forwarding false
dconf write /org/freedesktop/ibus/engine/hangul/initial-input-mode "'hangul'"
```

- 按 `Super+Space`，或点一下标记，就切换到下一个已安装的语言，最后回到 A，即普通字母；在 A 时，没有任何按键会交给 IBus。
- 候选词显示在光标旁边。请用按键选择：候选列表不接受点击。
- Soul 不把密码交给 IBus：自己的锁屏如此，程序标明为密码的输入框也如此。没有标明的，它认不出来。
- 在你自己的 `rules.py` 里写 `IBUS = False`，从下次登录起就全部关闭。

## 按键

| 按键 | 作用 |
|---|---|
| 单独按 `Super` | 总览：所有窗口、所有桌面；`Delete` 关闭带边框的窗口 |
| `Super` + 方向键 | 一半、四分之一、占满屏幕、最小化 |
| `Ctrl+Super+Left`、`Right` | 那一侧的下一个桌面；加上 `Shift`，窗口一起过去 |
| `Super+F`、`M`、`H`、`Q` | 当前窗口：全屏、最大化、最小化、关闭 |
| `Super+Tab` | 下一个窗口 |
| `Super+Return` | 终端 |
| `Super+Space` | 下一种语言：字母、中文、日文、韩文 |
| `Super+N` | 消息 |
| `Super+L` | 锁屏 |
| `Super+I` | 检查器 |
| `Super+R` | 重新加载 Soul 的代码，窗口都保留 |
| 键盘上的音量键 | 调大、调小、静音；点击顶栏的喇叭会打开滑块 |
| `Ctrl+Alt+0` | 圆钮，隐藏时也有效 |

它们都是 `rules.py` 里的一行行代码，你可以改成自己的。

## 从登录界面进入真实屏幕

```bash
soul entry | sudo tee /usr/local/share/wayland-sessions/soul.desktop
```

然后在登录界面选择 Soul（在 GDM 里：选好用户名之后点齿轮）。Ctrl+Alt+F1 到 F12 照常切换终端，离开 Soul 时窗口会等着你。有两块显卡时，`soul gpu` 列出它们，`soul gpu nvidia` 选择负责绘图的那块，下次登录生效。如果你已经登录了另一个桌面，GDM 会先要求结束那一个。

## Soul 自己的登录界面（Debian）

Debian 包（x86_64）里的 Soul 带有自己的登录界面。它也能启动这台电脑上的其他 Wayland 桌面，比如 GNOME：输入密码之前用左右方向键选择，下次会记住。

```bash
curl -LO https://github.com/congzhangzh/soul-desktop/releases/latest/download/soul-desktop_amd64.deb
sudo apt install ./soul-desktop_amd64.deb    # 如果已有别的登录界面，apt 会问用哪一个
soul dm                                      # 现在用的是哪个，还有哪些
soul dm soul                                 # 以后用 Soul；如果它没有出现，就回到原来的那个
```

`soul dm gdm` 换回去；登录界面坏了的时候，也可以通过 ssh 或文本终端（Ctrl+Alt+F3）执行。哪里不对，`soul doctor` 会告诉你。GDM 更新之后，你的选择不变。只有用 GDM 登录时，GNOME 才能锁屏。

## 给智能体和测试

```
soul headless &
soul ask '{"do": "windows"}'
soul ask '{"do": "tile", "id": 3, "place": "top left"}'     # 或 left、maximized、normal……
soul ask '{"do": "desktops"}'  # 加 "desktop": {"x": 2} 去那个桌面，{"id": 5, "x": 2} 带上窗口，{"place": "new"} 新建
soul ask '{"do": "state"}'     # "watched"：谁在录制，录什么
soul ask '{"do": "stats"}'     # 检查器的数字；"under"：指针下面是什么
soul shot now.png
soul key 'hello'
soul log -f                   # Soul 和它的各部分写了什么；-a：还包括别人让它做的事
soul nest                     # 在第一个 Soul 的窗口里再开一个，用于调试
soul in nest shot inner.png   # 任何命令都可以这样发给里面那个
```

控制套接字只对你自己的用户开放。**能连上它的智能体，不用问你就能操作：** 只交给你信任的程序。沙盒应用（Flatpak）看不到这个套接字。

## 还没有的

- 沙盒应用的围栏：和这里的任何 Wayland 程序一样，它们仍然可以截屏、读剪贴板和输入文字。
- 在 X11 程序里输入中文、日文和韩文：文字会错乱，所以不支持。Qt 程序：还没有试过。
- 自己的声音。
- 在窗口里或通过 RDP 时用 GPU 绘图；在真实屏幕上已经可以。
- 面向 Linux x86_64 以外系统的软件包。

## 构建

有了 wlroots 0.20 的头文件（`build.sh`），仓库就可以直接用 `./soul run`（或 `uv run soul run`）运行。打包：

```
podman run --rm -v .:/soul:ro -v ./dist/core:/out quay.io/pypa/manylinux_2_34_x86_64 /soul/packaging/core.sh
SOUL_CORE_DIR=$PWD/dist/core uv build --wheel
```

## 感谢

Soul 站在许多人的工作之上。

- **[FreeRDP](https://www.freerdp.com/) 社区**给了我尝试想法的机会，也推动了这个项目的诞生。特别感谢维护者们，他们用心维护着整个社区。他们仔细的评审和建议教了我很多，尤其是关于常数复杂度，O(1)。
- **Python、Wayland 和 X** 让这一切运行起来。
- **[Window Maker](https://www.windowmaker.org/)**：程序坞的方块就来自它。感谢让它一直活着的人们。
- **Red Hat、Solaris、SUSE、FreeBSD、Fedora、Arch Linux、Debian 和 Mac OS X：** 这些年我按这个顺序都试过，它们的社区和手册教了我很多。我大部分时间读的都是 Arch 的文档。
- **KDE 和 GNOME：** 它们争论，我倾听，两个我都爱，更偏爱 GNOME 一点。
- **DOS，还有 QBasic、Turbo C 和 Turbo Pascal：** 我的黑客岁月，那时我用 `DEBUG.EXE` 写汇编。
- **Windows 3.2、95、98、2000、Me、XP、7、8、10 和 11** 也是这一路的一部分。我自己最喜欢 Windows 2000。

## 支持的系统

2027-01-01 测试。“不支持”也是一种状态，小数字指向原因。

| 系统 | 处理器 | 旧稳定版 | 稳定版 | 测试版、滚动更新 |
|---|---|---|---|---|
| **Debian** | x64 | 12 ⛔<sup>1</sup> | 13 ✅ | testing ✅ |
| | arm64 | 12 ⛔<sup>1</sup> | 13 ✅ | testing ✅ |
| | riscv64 | – | – | testing ✅<br><sub>基本功能，源码构建</sub> |
| **Ubuntu** | x64 | 24.04 LTS ⛔<sup>1</sup> | 26.04 LTS ✅ | 26.10 ✅<br><sub>短期支持</sub> |
| | arm64 | 24.04 LTS ⛔<sup>1</sup> | 26.04 LTS ✅ | – |
| **Fedora** | x64 | 44 ✅ | 45 ✅ | Rawhide ✅ |
| | arm64 | 44 ✅ | 45 ✅ | Rawhide ⛔<sup>2</sup> |
| **openSUSE** | x64 | Leap 16.0 ⛔<sup>1</sup> | Leap 16.1 ⛔<sup>1</sup> | Tumbleweed ✅ |
| | arm64 | Leap 16.0 ⛔<sup>1</sup> | Leap 16.1 ⛔<sup>1</sup> | Tumbleweed ✅ |
| **Arch Linux** | x64 | | | 滚动更新 ✅ |
| **Red Hat** | x64, arm64 | 9 ⛔<sup>3</sup> | 10 ⛔<sup>1</sup> | CentOS Stream 10 ⛔<sup>1</sup> |
| **FreeBSD** | x64 | 14.5 ✅<br><sub>基本功能，源码构建</sub> | 15.2 ✅<br><sub>基本功能，源码构建</sub> | – |
| | arm64 | – | 15.2 ✅<br><sub>基本功能，源码构建</sub> | – |
| **NetBSD** | x64, arm64 | 10 ⛔<sup>4</sup> | 11.1 ⛔<sup>5</sup> | – |
| **GNU Hurd** | x64 | | | Debian ✅<br><sub>在虚拟机里，需要[补丁](https://github.com/congzhangzh/soul-os/tree/main/hurd/patches)</sub> |
| | arm64 | | | ⛔<sup>6</sup> |

✅ Soul 的全部功能可用 · ✅ 带“基本功能”：测试过程序、打字和程序坞，需要从源码构建，FreeBSD 的做法见 `test/system-bsd.sh` · ✅ 带“补丁”：桌面、打字和终端可用，X11 程序和声音不行；Soul 和它下面的部件都要打补丁再构建，[步骤见 Soul OS](https://github.com/congzhangzh/soul-os/blob/main/hurd/README.md) · ⛔ 不支持：没有支持计划，也不再测试 · – 没有测试 · 空白：没有这种版本

不支持的原因：

1. 软件包里没有 GTK 4 layer shell，所以没有程序坞和菜单栏
2. GTK 程序会自行退出，原因不明
3. 它的 Python 是 3.9，太旧
4. 软件包里没有 wlroots
5. GTK 4 会停止，只有 Soul 的核心能启动
6. 软件包里没有 Wayland 库

- x64 上的 Debian 13 是必须的：只有它能拦住发布，其他系统在每次发布之后再试。只有 x64 上的 Linux 有可安装的软件包。
- 以上都在容器、虚拟机或模拟器里测试，没有真实的屏幕、显卡和声音。

## 许可证

Apache-2.0。软件包里还带有 wlroots、wayland、libxkbcommon、pixman、libdrm 和 libffi，它们各自的许可证（MIT 类）在`soul_desktop/licenses` 里。
