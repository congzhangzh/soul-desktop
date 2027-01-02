"""The system's own login check, PAM, as much of it as Soul needs: lock.py asks it for a password, login.py opens and
closes a whole login with it. A password goes to PAM and is kept nowhere."""
import ctypes
import os

OK, QUESTIONS, NOTES = 0, (1, 2), (3, 4)
NO_EMPTY_PASSWORD, ESTABLISH, DELETE, TTY = 1, 2, 4, 3


class Message(ctypes.Structure):
    _fields_ = [("style", ctypes.c_int), ("text", ctypes.c_char_p)]


class Response(ctypes.Structure):
    _fields_ = [("text", ctypes.c_void_p), ("code", ctypes.c_int)]


TALK = ctypes.CFUNCTYPE(ctypes.c_int, ctypes.c_int, ctypes.POINTER(ctypes.POINTER(Message)),
                        ctypes.POINTER(ctypes.POINTER(Response)), ctypes.c_void_p)


class Conversation(ctypes.Structure):
    _fields_ = [("talk", TALK), ("data", ctypes.c_void_p)]


def person(who):
    """Is this passwd entry somebody who logs in, and not one of the system's own programs or a closed account?"""
    return 1000 <= who.pw_uid < 60000 and os.path.basename(who.pw_shell) not in ("nologin", "false", "")


class Login:
    """One user with one of the files in /etc/pam.d. right() needs no special rights: PAM's own helper reads the shadow
    file for the user who asks. open() and close() are for root."""

    def __init__(self, service, user):
        self.pam, self.libc, self.password, self.notes = ctypes.CDLL("libpam.so.0"), ctypes.CDLL(None), None, []
        self.libc.calloc.restype = self.libc.strdup.restype = ctypes.c_void_p
        self.libc.calloc.argtypes, self.libc.strdup.argtypes = [ctypes.c_size_t] * 2, [ctypes.c_char_p]
        self.pam.pam_start.argtypes = [ctypes.c_char_p, ctypes.c_char_p, ctypes.POINTER(Conversation),
                                       ctypes.POINTER(ctypes.c_void_p)]
        for name in ("authenticate", "acct_mgmt", "setcred", "open_session", "close_session", "end", "strerror"):
            getattr(self.pam, f"pam_{name}").argtypes = [ctypes.c_void_p, ctypes.c_int]
        self.pam.pam_strerror.restype = ctypes.c_char_p
        self.pam.pam_putenv.argtypes = [ctypes.c_void_p, ctypes.c_char_p]
        self.pam.pam_set_item.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_char_p]
        self.pam.pam_getenvlist.argtypes = [ctypes.c_void_p]
        self.pam.pam_getenvlist.restype = ctypes.POINTER(ctypes.c_char_p)
        self.handle, self.conversation = ctypes.c_void_p(), Conversation(TALK(self.talk), None)
        self.need("start", self.pam.pam_start(service.encode(), user.encode(), ctypes.byref(self.conversation),
                                              ctypes.byref(self.handle)))

    def talk(self, count, messages, responses, _):
        answers = ctypes.cast(self.libc.calloc(count, ctypes.sizeof(Response)), ctypes.POINTER(Response))
        for i in range(count):
            said = messages[i].contents
            if said.style in QUESTIONS and self.password is not None:
                answers[i].text = self.libc.strdup(self.password.encode())
            elif said.style in NOTES and said.text:
                self.notes.append(said.text.decode("utf-8", "replace"))
        responses[0] = answers
        return OK

    def need(self, what, answer):
        if answer != OK:
            why = self.pam.pam_strerror(self.handle, answer) or b"?"
            raise PermissionError(f"PAM, {what}: {why.decode('utf-8', 'replace')}")

    def right(self, password):
        """Is it this user's password? A wrong one takes PAM a few seconds, on purpose."""
        self.password = password
        try:
            return self.pam.pam_authenticate(self.handle, NO_EMPTY_PASSWORD) == OK
        finally:
            self.password = None

    def allowed(self):
        """May this user come in now? An account can be closed, or its password too old."""
        return self.pam.pam_acct_mgmt(self.handle, 0) == OK

    def open(self, env, tty=None):
        """The login begins; the answer is env, with what PAM adds to it."""
        if tty:
            self.pam.pam_set_item(self.handle, TTY, tty.encode())
        for name, value in env.items():
            self.pam.pam_putenv(self.handle, f"{name}={value}".encode())
        self.need("setcred", self.pam.pam_setcred(self.handle, ESTABLISH))
        self.need("open_session", self.pam.pam_open_session(self.handle, 0))
        given, whole = self.pam.pam_getenvlist(self.handle), dict(env)
        for i in range(10000):
            if not given or not given[i]:
                break
            name, _, value = given[i].decode("utf-8", "surrogateescape").partition("=")
            whole[name] = value
        return whole

    def close(self):
        self.pam.pam_close_session(self.handle, 0)
        self.pam.pam_setcred(self.handle, DELETE)
        self.end()

    def end(self):
        self.pam.pam_end(self.handle, OK)
