# Soul

[English](https://github.com/congzhangzh/soul-desktop/blob/main/README.md) · 日本語 · [Français](https://github.com/congzhangzh/soul-desktop/blob/main/README.fr.md) · [简体中文](https://github.com/congzhangzh/soul-desktop/blob/main/README.zh-Hans.md)

**コードを読み通せるほど小さく、使いながら変えられる Linux デスクトップ。**

<table>
<tr>
<td width="50%" valign="top"><a href="https://raw.githubusercontent.com/congzhangzh/soul-desktop/demo/demo.webp"><img src="https://raw.githubusercontent.com/congzhangzh/soul-desktop/demo/demo.webp" alt="使用中の Soul：ドックからアプリを起動し、メニューバーでウィンドウを最大化し、ウィンドウを動かし、一覧ですべてを見る"></a><br>
<b>Soul Desktop：お使いの Linux で</b></td>
<td width="50%" valign="top"><a href="https://github.com/congzhangzh/soul-os"><img src="https://raw.githubusercontent.com/congzhangzh/soul-os/demo/soul-os.webp" alt="GNU Hurd 上の Soul OS：ロック画面、パスワード、カーネル名を示す端末、左右に並ぶ二つのウィンドウ、ウェブのページ、そして全ウィンドウの一覧"></a><br>
<b><a href="https://github.com/congzhangzh/soul-os">Soul OS</a>：同じデスクトップを GNU Hurd で</b></td>
</tr>
</table>

*イメージ画像ではありません。このページの動画はすべて、CI かテスト用コンテナの中で（Soul OS は仮想マシンの中で）、スクリプトが本物の Soul を録画したものです。*

```
uvx soul-desktop run        # Wayland デスクトップのウィンドウとして開く。ウィンドウを閉じれば終了
```

[インストール方法と対応システム](#試す)

**Soul の本**。使う人にも、中を知りたい人にも。使い方、この形にした理由、動く仕組み、元気に保つ方法。リリースごとに新しくなる PDF です：[English](https://github.com/congzhangzh/soul-desktop/releases/latest/download/soul-desktop.en.pdf) · [日本語](https://github.com/congzhangzh/soul-desktop/releases/latest/download/soul-desktop.ja.pdf) · [Français](https://github.com/congzhangzh/soul-desktop/releases/latest/download/soul-desktop.fr.pdf) · [简体中文](https://github.com/congzhangzh/soul-desktop/releases/latest/download/soul-desktop.zh-Hans.pdf) · [繁體中文](https://github.com/congzhangzh/soul-desktop/releases/latest/download/soul-desktop.zh-Hant.pdf)

**Soul を人に見せるためのスライド**、15 ページ、リリースごとに新しくなります：[English](https://github.com/congzhangzh/soul-desktop/releases/latest/download/soul-desktop.slides.en.pdf) · [日本語](https://github.com/congzhangzh/soul-desktop/releases/latest/download/soul-desktop.slides.ja.pdf) · [Français](https://github.com/congzhangzh/soul-desktop/releases/latest/download/soul-desktop.slides.fr.pdf) · [简体中文](https://github.com/congzhangzh/soul-desktop/releases/latest/download/soul-desktop.slides.zh-Hans.pdf) · [繁體中文](https://github.com/congzhangzh/soul-desktop/releases/latest/download/soul-desktop.slides.zh-Hant.pdf)

**[Soul OS](https://github.com/congzhangzh/soul-os)** は姉妹プロジェクトです。このデスクトップを中心にした一つのシステムで、Linux の上で育ち、GNU Hurd を目指しています。[自分の Hurd をコマンド一つで起動](https://github.com/congzhangzh/soul-os/blob/main/hurd/start/README.md)することも、[その本](https://github.com/congzhangzh/soul-os/releases/latest)を読むこともできます。

ドック、1 本のメニューバー、ほとんどのプログラムに共通のタイトルバー、タイル配置、複数のデスクトップがあります。ウィンドウの動作は 1 つの Python ファイルに書かれています。保存すると、開いているウィンドウはそのままで、デスクトップがすぐに従います。描画とプロトコルは C の wlroots が受け持ち、それ以外はすべて Python が決めます。メインループは asyncio だけです。

**アルファ版です。** 毎日使う 1 人のユーザーと、そのそばで働くエージェントのために、小さな一歩ずつ作っています。

## 気に入ってもらえそうな理由

- **手がもう知っています。** ドック、メニューバー、端に吸い付くウィンドウ、`Super` + 矢印キー。どのシステムから来ても、覚えることはわずかです。
- **小さい。** Python が約 5700 行と、C のファイルが 1 つ。
- **どこでも動きます。** ウィンドウの中でも、ログイン画面から実際の画面でも、[遠くのブラウザーの中](#freerdp-でどこからでも自分のデスクトップ)でも。
- **プログラムからも使えます。** ウィンドウの一覧、クリック、キー入力、スクリーンショットが 1 行で頼めるので、テストもエージェントもあなたと同じデスクトップで動きます。
- **システムに手を加えません。** wlroots 0.20 はパッケージに入っていて、Soul 自体に root は不要です。

## できること

### ウィンドウを半分や 4 分の 1 に

![ウィンドウを端へ、別のウィンドウを隅へドラッグすると、枠が置かれる場所を示す。続いて矢印キーで同じことをする](https://raw.githubusercontent.com/congzhangzh/soul-desktop/demo/tiling.webp)

- ウィンドウを左右の端へドラッグすると半分、隅なら 4 分の 1、上端なら画面いっぱいになります。置かれる場所は枠で示されます。そこから引き離すと、元の大きさに戻ります。
- `Super` + 矢印キーでも、一段ずつ動かせます。左半分、次に左上の 4 分の 1、という具合です。
- `rules.py` の `GAP` はウィンドウのまわりのすき間です。0 にするとなくなります。

### タイトルバー

![ウィンドウを最小化してドックから戻し、レイアウトのメニュー、2 つのウィンドウを並べる、全画面、閉じる](https://raw.githubusercontent.com/congzhangzh/soul-desktop/demo/titlebar.webp)

- 丸いボタンが 3 つ：閉じる、最小化、全画面。タイトルバーをデスクトップに任せるプログラムなら、X11 のものも含めて、すべて同じタイトルバーになります。（Chrome では：設定 → デザイン →「システムのタイトルバーを使用」。）
- 3 つ目のボタンにポインターを置くと、小さな図のメニューが開きます：半分、4 分の 1、画面いっぱい、または直前の 2 つか 4 つのウィンドウを並べる。自分でタイトルバーを描くプログラムでは、メニューバーにあるそのプログラムのメニューに同じ図があります。

### 複数のデスクトップ

![上にデスクトップが並ぶ一覧：1 つ追加し、ウィンドウをそこへドラッグし、キーで切り替える](https://raw.githubusercontent.com/congzhangzh/soul-desktop/demo/desktops.webp)

- 一覧（`Super` キーだけを押すか、ドックの最初のボタン）には、すべてのウィンドウが小さな図で、上にはデスクトップが並びます。クリックでそこへ移動、+ で追加、X で閉じます。閉じたデスクトップのウィンドウは隣へ移ります。
- ウィンドウを移すには、その図をデスクトップへドラッグするか、ウィンドウを画面の横の端で 1 秒ほど保持します。
- 全画面は、それ自体が 1 つのデスクトップです。
- デスクトップはモニターごとにあります。モニターを外したり、リモートデスクトップから離れたりすると、メインのモニターで待っています。モニターが戻れば、どのウィンドウも元の場所に戻ります。

### ドックとメニューバー

![ドックが小さく、大きくなり、左、右へ動き、また下に戻る](https://raw.githubusercontent.com/congzhangzh/soul-desktop/demo/dock.webp)

- ドックには GNOME のお気に入りが並びます。GNOME がなければ、入っているアプリを種類ごとに 1 つずつ。点は動いているアプリの印です。ほかの動いているアプリは、線をはさんで右側に並びます。
- アプリをクリックすると前面に出て、もう一度クリックすると次のウィンドウになります。中クリックで新しいウィンドウ。右クリックではそのウィンドウの一覧が出て、アプリをドックに残したり、外したりできます。アプリをドックの別の場所へドラッグすると、そのままそこに残ります。
- ドックは小、中、大の 3 種類で、左、下、右に置けます。どれも丸ボタンのメニューから 1 クリックです。
- 上のメニューバーには、Soul のメニュー、使用中のアプリのメニュー、時計と新しいメッセージの数があります。アプリが自分のコマンドを公開していれば、それもアプリのメニューに並びます。たとえば Ghostty の New tab や Split right です。
- メッセージ（通知）は右上に出ます。時計をクリックすると、すべて開きます。
- 何かが記録しているあいだは、どのモニターでも右上の隅に丸い印が出ます。全画面のウィンドウ、メニュー、ロック画面も含めて、すべての上に表示されます。赤はプログラムが記録中、灰色はリモートデスクトップのサーバーだけが記録中という意味です。メニューバーでこの印をクリックすると、どのプログラムが何を取っているかがわかります：画面、マイク、音（コンピューターが再生する音）、カメラ。

### テーマ

![丸ボタンのメニューにあるテーマの一覧。選ぶたびにデスクトップ全体の見た目が変わる](https://raw.githubusercontent.com/congzhangzh/soul-desktop/demo/themes.webp)

丸ボタンのメニューから選びます。系統は 4 つです：

| 系統 | テーマ |
|---|---|
| Soul と今のデスクトップ | Soul 独自の見た目、macOS、GNOME |
| Microsoft | DOS、Windows 3.1、95、98、2000、XP、Vista、7、8、10、11 |
| Motif | Motif、Solaris（CDE） |
| NeXTSTEP | NeXTSTEP、Window Maker |

どれもそれらのシステムにならって Soul が自分で描いたもので、コピーしたものはありません。

同じメニューに、どのテーマにも効く切り替えが 3 つあります：

- **Look**（明るさ）、☀ か ☾：どのテーマにも明るい面と暗い面があります。この設定に対応するプログラムもすぐに切り替わります。
- **Night vision**（夜間モード）：夜のために、画面全体の青と緑を弱めます。リモートデスクトップでも使えます。コンピューター自身の画面ではグラフィックカードが処理します。仮想マシンなど、一部のカードではできません。
- **Text**（文字の大きさ）、S・M・L：Soul と、この設定に対応する GTK などのプログラムの文字の大きさを変えます。

### 中を見る

`Super+I` は、Soul が今していることを普通の言葉で示し、ポインターの下のウィンドウを線で囲みます。丸ボタンのメニューの「A Soul inside this one」は 2 つ目のデスクトップをウィンドウで開くので、自分のデスクトップを危険にさらさずに試せます。

![ウィンドウが動く間、インスペクターが数える。続いて最初の Soul の中に 2 つ目が開く](https://raw.githubusercontent.com/congzhangzh/soul-desktop/demo/debug.webp)

### 動作を変える

ルールは Python で書かれていて、保存すると読み直されます。ウィンドウは開いたままです。Soul のメニューの Preferences で、自分のファイル`~/.config/soul/rules.py` が開きます。Soul のルール（`soul rules` で表示）を土台にしていて、変えるところだけを書きます。

![ターミナルで rules.py に 1 行足すと、Soul のメニューにすぐ新しい項目が出る](https://raw.githubusercontent.com/congzhangzh/soul-desktop/demo/rules.webp)

Soul 自体を開発するときも、2 つ目の Soul は要りません。コードを保存して `Super+R` を押すか、丸ボタンのメニューで Reload を選びます。

| 変えたもの | 反映のしかた | ウィンドウ |
|---|---|---|
| `rules.py` | 保存する | 残る |
| ドック、バー、丸ボタン、メッセージ、インスペクター | 保存する | 残る |
| `theme.py`：テーマの見た目 | 保存する | 残る |
| `compositor.py`：ウィンドウ、キー、一覧の動作 | `Super+R` | 残る |
| `core.c`：描画と Wayland | ログインし直す | 閉じる |

読み込めないコードは何も変えず、間違いの場所をメッセージが知らせます。読み込めても動作が間違っているコードはすぐに効いてしまうので、大きな変更はまず「Soul の中の Soul」で試してください。エージェントは `soul ask '{"do": "reload"}'` で同じことができます。

### ほかにも

- 右上の**丸ボタン**は Soul 自体のためのもので、仮想マシンのビューアーにあるものと同じです：最小化、最大化、全画面、終了、この中にもう 1 つの Soul。
- 丸ボタンのメニューの **Is all well?**、または `soul doctor` は、キーチェーン、画面共有、音、X11 のプログラム、ファイルの監視、Soul のコードを調べます。問題には直し方が付きます。クリックするとコマンドがコピーされるだけで、勝手に実行されることはありません。
- **画面共有**（OBS やビデオ通話）にはパッケージがもう 1 つ必要です：`sudo apt install xdg-desktop-portal-wlr slurp`。
- **ドラッグ＆ドロップ**は、プログラムの中でも、プログラムの間でも使えます。ただし、X11 と Wayland のプログラムの間ではまだ使えません。
- **複数のモニター：** Soul のメニューの Monitors… で、メニューバーとドックを置くメインのモニターと、ほかのモニターの位置を選びます。
- **ロック：** システムのパスワードで開きます。確認するのは PAM です。`SOUL_LOCKED=1 soul session` で、ロックした状態で起動します。
- 別のデスクトップの**ウィンドウの中**では、Soul は自分のタイトルバーを持ち、丸ボタンでそのウィンドウも操作できます。`SOUL_SIZE=1600x900 soul run` で最初の大きさを決めます。`Super` キーは先にそのデスクトップが受け取ります。丸ボタンの「Take all keys」で Soul に渡せます。

## FreeRDP でどこからでも自分のデスクトップ

Soul には家族がいます。サーバーからブラウザーまで 1 つの FreeRDP でまとめた、私たちの [FreeRDP キット](https://github.com/congzhangzh/rdp-release-kit)です。その**セッションマネージャー**は、ログインすると Soul を起動し、離れても動かし続けます。**シャドウサーバー**はパスワードを確認し、デスクトップを表示します。だから、あるコンピューターで始めて、次のコンピューターで続けられます。どのウィンドウも元の場所にあります。

<table>
<tr>
<td width="50%" valign="top"><a href="https://congzhangzh.github.io/freerdp-web/#web-sesman-soul"><img src="https://raw.githubusercontent.com/congzhangzh/freerdp-web/main/docs/media/web-sesman-soul.webp" alt="ログインすると Soul が起動する。ページを閉じ、小さい画面から再びログインすると、同じ 2 つのウィンドウがある"></a><br>
<b>セッションマネージャー：デスクトップが待っていてくれる</b></td>
<td width="50%" valign="top"><a href="https://congzhangzh.github.io/freerdp-web/#web-soul"><img src="https://raw.githubusercontent.com/congzhangzh/freerdp-web/main/docs/media/web-soul.webp" alt="ブラウザーの中の Soul：プログラムを開き、文字を打ち、ウィンドウを動かし、動画を見る"></a><br>
<b>ブラウザーの中の Soul。手元には何もインストールしない</b></td>
</tr>
</table>

画像をクリックすると動画全体が見られます。同じ家族で Windows や Mac のコンピューターも表示できます：[すべての動画と Web ページ](https://congzhangzh.github.io/freerdp-web/)。

接続先にしたい Linux コンピューターに、まず[試す](#試す)のパッケージを入れてから：

```
sudo apt install pipewire wireplumber libxtst6       # デスクトップのない Debian には無く、サーバーに必要
uv tool install soul-desktop                         # サーバーは ~/.local/bin の `soul` を探す
uvx rdp-kit-server@latest install --mode headless    # セッションマネージャー。動いているデスクトップがなければ起動する
uvx rdp-kit-server@latest desktop soul               # これ以降、ログインすると Soul になる
```

あとは RDP アプリか Web ページから、アカウントのパスワードでポート 3388 に接続します。設定を変えるまで、サーバーはそのコンピューターの中からの接続しか受け付けません：[安全に接続する方法](https://github.com/congzhangzh/freerdp-web#connect)。このポートは決してインターネットに公開しないでください。

## 試す

```
uvx soul-desktop doctor     # 足りないシステムパッケージを教えてくれる
uvx soul-desktop run
```

`uvx` は [uv](https://docs.astral.sh/uv/) に付いてきます。使い続けるなら `uv tool install soul-desktop`。その後のコマンドは `soul` です。

**必要なもの：** glibc 2.34 以降の Linux x86_64。さらにディストリビューションの GTK 4 とその Python バインディング（GLib 2.80 以降）、それに小さなツールがいくつか：

```
# Debian 13
sudo apt install python3-gi python3-gi-cairo python3-cairo gir1.2-gtk-4.0 gir1.2-gtk4layershell-1.0 \
    libgtk4-layer-shell0 dbus-daemon dconf-cli grim wtype
```

X11 のプログラムには Xwayland も必要です：`sudo apt install xwayland`。

**Soul が動くシステム：** x86_64 の Debian 13 と testing、Ubuntu 26.04 と 26.10、Fedora 44 と 45、openSUSE Tumbleweed、Arch Linux。Debian、Ubuntu 26.04、Fedora、Tumbleweed は、ソースからビルドすれば arm64 でも動きます。Debian 12、Ubuntu 24.04、openSUSE Leap、Red Hat では使えません。

FreeBSD と、riscv64 の Debian testing でも、ソースからビルドすれば基本の機能が動きます。Debian GNU/Hurd では、仮想マシンで、[パッチ](https://github.com/congzhangzh/soul-os/tree/main/hurd/patches)を当てれば動きます。[すべてのシステム、リリースごと](#対応システム)

上のパッケージ名は Debian のものです。お使いのシステムで足りないものは、インストールするコマンドと一緒に `soul doctor` が教えます。

## 中国語、日本語、韓国語

Soul は、お使いのディストリビューションの入力メソッド IBus を使います。書きたい言語のものをインストールして、一度ログアウトし、ログインし直してください：

```
sudo apt install ibus-libpinyin ibus-mozc ibus-hangul fonts-noto-cjk
```

| 言語 | パッケージ | バーの印 | 入力 | 結果 | GTK 4 | foot | Chromium |
|---|---|:-:|---|---|:-:|:-:|:-:|
| 中国語 | `ibus-libpinyin` | 中 | nihao | 你好 | ✅ | ✅ | ✅ |
| 日本語 | `ibus-mozc` | あ | nihongo | 日本語 | ✅ | ✅ | ✅ |
| 韓国語 | `ibus-hangul` | 한 | gksrmf | 한글 | ✅ | ✅ | ✅ |

✅ Debian 13 のコンテナで確認済み。韓国語は、次の 2 つの設定を一度だけ行った場合です。設定しないと、IBus 1.5.32 は韓国語でスペースキーを飲み込み、`Shift+Space` を押すまで韓国語が始まりません：

```
dconf write /org/freedesktop/ibus/engine/hangul/use-event-forwarding false
dconf write /org/freedesktop/ibus/engine/hangul/initial-input-mode "'hangul'"
```

- `Super+Space` を押すか、印をクリックすると、インストールされている次の言語に切り替わり、最後に A（ふつうの英字）へ戻ります。A のときは、キーが IBus に渡ることはありません。
- 変換候補はカーソルのそばに出ます。選ぶのはキーだけで、一覧はクリックを受け取りません。
- Soul はパスワードを IBus に渡しません。自分のロック画面でも、プログラムがパスワード用と示した欄でも同じです。示されていない欄は見分けられません。
- 自分の `rules.py` に `IBUS = False` と書くと、次のログインからすべてオフになります。

## キー

| キー | 動作 |
|---|---|
| `Super` だけ | 一覧：すべてのウィンドウとデスクトップ。`Delete` で枠の付いたウィンドウを閉じる |
| `Super` + 矢印 | 半分、4 分の 1、画面いっぱい、最小化 |
| `Ctrl+Super+Left`、`Right` | その側の次のデスクトップ。`Shift` を足すとウィンドウも一緒に移る |
| `Super+F`、`M`、`H`、`Q` | 使用中のウィンドウ：全画面、最大化、最小化、閉じる |
| `Super+Tab` | 次のウィンドウ |
| `Super+Return` | ターミナル |
| `Super+Space` | 次の言語：英字、中国語、日本語、韓国語 |
| `Super+N` | メッセージ |
| `Super+L` | ロック |
| `Super+I` | インスペクター |
| `Super+R` | Soul のコードを読み直す。ウィンドウは残る |
| キーボードの音量キー | 音を大きく、小さく、消す。バーのスピーカーをクリックすると、スライダーが開きます |
| `Ctrl+Alt+0` | 丸ボタン。隠れているときも |

どれも `rules.py` の中の行なので、自由に変えられます。

## ログイン画面から、実際の画面で

```bash
soul entry | sudo tee /usr/local/share/wayland-sessions/soul.desktop
```

あとはログイン画面で Soul を選びます（GDM では、名前を選んだあとの歯車）。Ctrl+Alt+F1 から F12 はいつもどおり端末を切り替え、その間もウィンドウは待っています。グラフィックカードが 2 枚あるときは、`soul gpu` で一覧を表示し、`soul gpu nvidia` で描画するほうを選びます。次のログインから有効です。すでに別のデスクトップにログインしていると、GDM は先にそれを終えるよう求めます。

## Soul のログイン画面（Debian）

Debian パッケージ（x86_64）には、Soul 自身のログイン画面が入っています。GNOME など、このパソコンにあるほかの Wayland デスクトップも起動できます。パスワードを打つ前に左右のキーで選び、選んだものは次回も覚えています。

```bash
curl -LO https://github.com/congzhangzh/soul-desktop/releases/latest/download/soul-desktop_amd64.deb
sudo apt install ./soul-desktop_amd64.deb    # ほかのログイン画面があれば、どれを使うか apt が尋ねます
soul dm                                      # いまのログイン画面と、ほかにあるもの
soul dm soul                                 # これからは Soul。現れなければ、前のものに戻ります
```

`soul dm gdm` で元に戻せます。ログイン画面が壊れたときも、ssh やテキスト端末（Ctrl+Alt+F3）から使えます。おかしなところは `soul doctor` が知らせます。GDM が更新されても、選んだものは変わりません。GNOME の画面ロックは、GDM がログイン画面のときだけ働きます。

## エージェントとテストのために

```
soul headless &
soul ask '{"do": "windows"}'
soul ask '{"do": "tile", "id": 3, "place": "top left"}'     # ほかに left、maximized、normal など
soul ask '{"do": "desktops"}'  # "desktop": {"x": 2} でそこへ、{"id": 5, "x": 2} でウィンドウも、{"place": "new"} で新規
soul ask '{"do": "state"}'     # "watched"：誰が何を記録しているか
soul ask '{"do": "stats"}'     # インスペクターの数字。"under"：ポインターの下にあるもの
soul shot now.png
soul key 'hello'
soul log -f                   # Soul とその部品が書いたもの。-a：頼まれたことも
soul nest                     # 最初の Soul のウィンドウの中に 2 つ目を開く。デバッグ用
soul in nest shot inner.png   # どのコマンドも、中のほうに送れる
```

制御ソケットは自分のユーザーにだけ開いています。**そこに届くエージェントは、確認なしに操作できます。** 信頼するプログラムにだけ渡してください。サンドボックスのアプリ（Flatpak）からは、このソケットは見えません。

## まだないもの

- サンドボックスのアプリを囲う柵：ここのほかの Wayland プログラムと同じく、画面の撮影、クリップボードの読み取り、文字入力がまだできてしまいます。
- X11 のプログラムでの中国語、日本語、韓国語：文字が崩れるため、サポートしていません。Qt のプログラム：まだ試していません。
- Soul 自身の音。
- ウィンドウの中や RDP 越しでの GPU 描画。実際の画面ではすでに使えます。
- Linux x86_64 以外のシステム用のパッケージ。

## ビルドする

wlroots 0.20 のヘッダーがあれば（`build.sh`）、リポジトリはそのまま `./soul run`（または `uv run soul run`）で動きます。パッケージは：

```
podman run --rm -v .:/soul:ro -v ./dist/core:/out quay.io/pypa/manylinux_2_34_x86_64 /soul/packaging/core.sh
SOUL_CORE_DIR=$PWD/dist/core uv build --wheel
```

## 感謝

Soul は多くの人の仕事の上に立っています。

- **[FreeRDP](https://www.freerdp.com/) コミュニティ**は、アイデアを試す機会をくれて、このプロジェクトの誕生を後押ししてくれました。コミュニティ全体を丁寧に支えているメンテナーの皆さんに、特に感謝します。丁寧なレビューと助言から、とりわけ定数時間の計算量 O(1) について、本当に多くを学びました。
- **Python、Wayland、X** が、すべてを動かしています。
- **[Window Maker](https://www.windowmaker.org/)**：ドックの四角いタイルは、ここから来ています。今も守り続けている皆さんに感謝します。
- **Red Hat、Solaris、SUSE、FreeBSD、Fedora、Arch Linux、Debian、Mac OS X：** 長年のあいだに、この順番で全部試しました。どのコミュニティとマニュアルからも、本当に多くを学びました。いちばんよく読むのは Arch のドキュメントです。
- **KDE と GNOME：** 両者は議論し、私は耳を傾け、どちらも大好きです。GNOME のほうが少しだけ。
- **DOS と、QBasic、Turbo C、Turbo Pascal：** `DEBUG.EXE` でアセンブリを書いていた、私のハッカー時代。
- **Windows 3.2、95、98、2000、Me、XP、7、8、10、11** も、この道の一部でした。私のお気に入りは Windows 2000 です。

## 対応システム

2027-01-01 にテストしました。「対象外」も一つの状態です。小さな数字が理由を示します。

| システム | プロセッサー | 旧安定版 | 安定版 | テスト版、ローリング |
|---|---|---|---|---|
| **Debian** | x64 | 12 ⛔<sup>1</sup> | 13 ✅ | testing ✅ |
| | arm64 | 12 ⛔<sup>1</sup> | 13 ✅ | testing ✅ |
| | riscv64 | – | – | testing ✅<br><sub>基本機能、ソースから</sub> |
| **Ubuntu** | x64 | 24.04 LTS ⛔<sup>1</sup> | 26.04 LTS ✅ | 26.10 ✅<br><sub>短期サポート</sub> |
| | arm64 | 24.04 LTS ⛔<sup>1</sup> | 26.04 LTS ✅ | – |
| **Fedora** | x64 | 44 ✅ | 45 ✅ | Rawhide ✅ |
| | arm64 | 44 ✅ | 45 ✅ | Rawhide ⛔<sup>2</sup> |
| **openSUSE** | x64 | Leap 16.0 ⛔<sup>1</sup> | Leap 16.1 ⛔<sup>1</sup> | Tumbleweed ✅ |
| | arm64 | Leap 16.0 ⛔<sup>1</sup> | Leap 16.1 ⛔<sup>1</sup> | Tumbleweed ✅ |
| **Arch Linux** | x64 | | | ローリング ✅ |
| **Red Hat** | x64, arm64 | 9 ⛔<sup>3</sup> | 10 ⛔<sup>1</sup> | CentOS Stream 10 ⛔<sup>1</sup> |
| **FreeBSD** | x64 | 14.5 ✅<br><sub>基本機能、ソースから</sub> | 15.2 ✅<br><sub>基本機能、ソースから</sub> | – |
| | arm64 | – | 15.2 ✅<br><sub>基本機能、ソースから</sub> | – |
| **NetBSD** | x64, arm64 | 10 ⛔<sup>4</sup> | 11.1 ⛔<sup>5</sup> | – |
| **GNU Hurd** | x64 | | | Debian ✅<br><sub>仮想マシンで、[パッチ](https://github.com/congzhangzh/soul-os/tree/main/hurd/patches)つき</sub> |
| | arm64 | | | ⛔<sup>6</sup> |

✅ Soul のすべてが動く · ✅「基本機能」つき：プログラム、文字入力、ドックをテスト済み。ソースからビルドし、FreeBSD での手順は `test/system-bsd.sh` のとおり · ✅「パッチ」つき：デスクトップ、文字入力、ターミナルは動き、X11 のプログラムと音は動かない。Soul とその下の部品にパッチを当ててビルドする。[手順は Soul OS に](https://github.com/congzhangzh/soul-os/blob/main/hurd/README.md) · ⛔ サポート対象外：対応の予定はなく、テストももうしない · – テストしていない · 空欄：そのリリースはない

サポート対象外の理由：

1. GTK 4 の layer shell のパッケージがないため、ドックとバーがない
2. GTK のプログラムが終了してしまう。原因は不明
3. Python が 3.9 で古すぎる
4. wlroots のパッケージがない
5. GTK 4 が止まり、Soul のコアだけが起動する
6. Wayland のライブラリのパッケージがない

- x64 の Debian 13 が必須です。リリースを止められるのはこれだけで、ほかのシステムはリリースのたびに後から試します。インストールできるパッケージがあるのは x64 の Linux だけです。
- どれもコンテナー、仮想マシン、エミュレーターでのテストです。実際の画面、グラフィックカード、音は含みません。

## ライセンス

Apache-2.0。パッケージには wlroots、wayland、libxkbcommon、pixman、libdrm、libffi も入っています。それぞれのライセンス（MIT 系）は`soul_desktop/licenses` にあります。
