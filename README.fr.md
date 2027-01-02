# Soul

[English](https://github.com/congzhangzh/soul-desktop/blob/main/README.md) · [日本語](https://github.com/congzhangzh/soul-desktop/blob/main/README.ja.md) · Français · [简体中文](https://github.com/congzhangzh/soul-desktop/blob/main/README.zh-Hans.md)

**Un bureau Linux assez petit pour être lu, et que l'on modifie pendant qu'il tourne.**

<table>
<tr>
<td width="50%" valign="top"><a href="https://raw.githubusercontent.com/congzhangzh/soul-desktop/demo/demo.webp"><img src="https://raw.githubusercontent.com/congzhangzh/soul-desktop/demo/demo.webp" alt="Soul en action : des applications démarrent depuis le dock, la barre de menus agrandit une fenêtre, des fenêtres se déplacent, et la vue d'ensemble les montre toutes"></a><br>
<b>Soul Desktop, sur votre Linux</b></td>
<td width="50%" valign="top"><a href="https://github.com/congzhangzh/soul-os"><img src="https://raw.githubusercontent.com/congzhangzh/soul-os/demo/soul-os.webp" alt="Soul OS sur GNU Hurd : l’écran verrouillé, le mot de passe, un terminal qui nomme son noyau, deux fenêtres côte à côte, une page du web, et toutes les fenêtres à la fois"></a><br>
<b><a href="https://github.com/congzhangzh/soul-os">Soul OS</a> : le même bureau sur GNU Hurd</b></td>
</tr>
</table>

*Ce n'est pas une maquette : chaque film de cette page est enregistré depuis le vrai Soul par un script : en CI, dans un conteneur de test, et Soul OS dans une machine virtuelle.*

```
uvx soul-desktop run        # s'ouvre dans une fenêtre de votre bureau Wayland ; fermez la fenêtre pour quitter
```

[L'installer, et les systèmes où il fonctionne](#lessayer)

**Le livre de Soul**, pour qui l'utilise et pour les curieux : s'en servir, pourquoi il est bâti ainsi, comment il marche,
comment il reste en vie. À jour à chaque version, en PDF : [English](https://github.com/congzhangzh/soul-desktop/releases/latest/download/soul-desktop.en.pdf) · [日本語](https://github.com/congzhangzh/soul-desktop/releases/latest/download/soul-desktop.ja.pdf) · [Français](https://github.com/congzhangzh/soul-desktop/releases/latest/download/soul-desktop.fr.pdf) · [简体中文](https://github.com/congzhangzh/soul-desktop/releases/latest/download/soul-desktop.zh-Hans.pdf) · [繁體中文](https://github.com/congzhangzh/soul-desktop/releases/latest/download/soul-desktop.zh-Hant.pdf)

**Pour montrer Soul à d'autres**, 15 diapositives, à jour à chaque version : [English](https://github.com/congzhangzh/soul-desktop/releases/latest/download/soul-desktop.slides.en.pdf) · [日本語](https://github.com/congzhangzh/soul-desktop/releases/latest/download/soul-desktop.slides.ja.pdf) · [Français](https://github.com/congzhangzh/soul-desktop/releases/latest/download/soul-desktop.slides.fr.pdf) · [简体中文](https://github.com/congzhangzh/soul-desktop/releases/latest/download/soul-desktop.slides.zh-Hans.pdf) · [繁體中文](https://github.com/congzhangzh/soul-desktop/releases/latest/download/soul-desktop.slides.zh-Hant.pdf)

**[Soul OS](https://github.com/congzhangzh/soul-os)** est le projet frère : tout un système autour de ce bureau, né sur Linux et fait pour GNU Hurd.
[Démarrez votre propre Hurd](https://github.com/congzhangzh/soul-os/blob/main/hurd/start/README.md) avec une seule commande, ou lisez [son livre](https://github.com/congzhangzh/soul-os/releases/latest).

Il a un dock, une seule barre de menus, une même barre de titre pour la plupart des programmes, des fenêtres en mosaïque et
plusieurs bureaux. Un seul fichier Python dit comment les fenêtres se comportent : enregistrez-le, et le bureau suit aussitôt,
vos fenêtres toujours ouvertes. wlroots s'occupe du dessin et des protocoles en C ; Python, avec asyncio pour seule boucle
principale, décide de tout le reste.

**Alpha.** Il est fait pour une personne qui l'utilise chaque jour et pour les agents qui travaillent à ses côtés, un petit pas à la fois.

## Pourquoi il peut vous plaire

- **Vos mains le connaissent déjà.** Un dock, une barre de menus, des fenêtres qui se calent sur les bords, `Super` + flèches :
  peu de choses à apprendre, d'où que vous veniez.
- **Il est petit.** Environ 5700 lignes de Python et un seul fichier C.
- **Il tourne là où vous êtes :** dans une fenêtre, sur un vrai écran depuis la page de connexion, ou [loin de là, dans un navigateur](#votre-bureau-partout-avec-freerdp).
- **Les programmes s'en servent aussi.** Une ligne suffit pour demander les fenêtres, un clic, une touche ou une image : les tests et
  les agents travaillent sur le même bureau que vous.
- **Il laisse votre système tranquille.** wlroots 0.20 est dans le paquet, et Soul lui-même n'a jamais besoin de root.

## Ce qu'il fait

### Des fenêtres en moitiés et en quarts

![Une fenêtre est glissée vers le bord et une autre dans un coin, un cadre montre où elle va se poser ; puis les flèches font la même chose](https://raw.githubusercontent.com/congzhangzh/soul-desktop/demo/tiling.webp)

- Glissez une fenêtre vers le bord gauche ou droit pour une moitié, dans un coin pour un quart, en haut pour tout l'écran. Un cadre
  montre où elle va se poser. Éloignez-la, et elle reprend sa taille d'avant.
- Ou appuyez sur `Super` + flèches, pas à pas : moitié gauche, puis quart en haut à gauche, et ainsi de suite.
- `GAP`, dans `rules.py`, est l'espace autour des fenêtres ; 0 le supprime.

### La barre de titre

![Une fenêtre est réduite puis revient depuis le dock, le menu des dispositions, deux fenêtres côte à côte, le plein écran, et la fermeture](https://raw.githubusercontent.com/congzhangzh/soul-desktop/demo/titlebar.webp)

- Trois boutons ronds : fermer, réduire, plein écran. C'est la même barre de titre pour tous les programmes qui la laissent au bureau,
  y compris ceux de X11. (Dans Chrome : Paramètres, Apparence, « Utiliser la barre de titre du système ».)
- Laissez le pointeur sur le troisième, et un menu de petites images s'ouvre : moitiés, quarts, tout l'écran, ou les deux ou quatre
  dernières fenêtres côte à côte. Pour un programme qui dessine sa propre barre, elles sont dans son menu, dans la barre de menus.

### Plusieurs bureaux

![La vue d'ensemble avec les bureaux en haut : on en ajoute un, on y glisse une fenêtre, et les touches passent de l'un à l'autre](https://raw.githubusercontent.com/congzhangzh/soul-desktop/demo/desktops.webp)

- La vue d'ensemble (la touche `Super` seule, ou le premier bouton du dock) montre toutes les fenêtres en petit, avec les bureaux en
  haut. Cliquez sur l'un d'eux pour y aller, sur + pour en ajouter un, sur X pour en fermer un ; ses fenêtres passent au bureau voisin.
- Pour déplacer une fenêtre, glissez son image sur un bureau, ou tenez la fenêtre au bord latéral de l'écran pendant une seconde.
- Le plein écran est un bureau à lui seul.
- Chaque écran a ses propres bureaux. Quand vous le débranchez, ou quittez un bureau à distance, ils attendent sur l'écran principal.
  Quand il revient, chaque fenêtre retrouve sa place.

### Le dock et la barre de menus

![Le dock rapetisse, grandit, passe à gauche, à droite, puis revient en bas](https://raw.githubusercontent.com/congzhangzh/soul-desktop/demo/dock.webp)

- Le dock reprend vos favoris de GNOME ou, sans GNOME, une application de chaque sorte installée. Un point marque une application qui
  tourne ; les autres applications ouvertes se trouvent à droite, après un trait.
- Cliquez sur une application pour la mettre devant, et encore pour sa fenêtre suivante. Le clic du milieu ouvre une nouvelle fenêtre.
  Le clic droit les liste toutes, et garde l'application dans le dock ou l'en retire. Faites glisser une application à une autre place
  du dock : elle y reste.
- Le dock est petit, moyen ou grand, à gauche, en bas ou à droite : un clic pour chaque choix dans le menu du cercle.
- La barre de menus, en haut, contient le menu de Soul, celui de l'application active, et l'horloge avec le nombre de nouveaux messages.
  Le menu de l'application a aussi ses propres commandes, si elle en propose : New tab ou Split right dans Ghostty, par exemple.
- Les messages (notifications) apparaissent en haut à droite ; un clic sur l'horloge les ouvre tous.
- Pendant un enregistrement, un signe rond se trouve en haut à droite de chaque écran, au-dessus de tout : des fenêtres en plein écran,
  des menus et même du verrouillage. Rouge : un programme enregistre. Gris : seul le serveur de votre bureau à distance le fait. Cliquez
  dessus dans la barre de menus pour voir quels programmes, et ce qu'ils prennent : l'écran, le microphone, le son (ce que joue
  l'ordinateur) ou la caméra.

### Les thèmes

![La liste des thèmes dans le menu du cercle ; tout le bureau change d'aspect avec chacun](https://raw.githubusercontent.com/congzhangzh/soul-desktop/demo/themes.webp)

Choisissez-en un dans le menu du cercle. Il y a quatre familles :

| Famille | Thèmes |
|---|---|
| Soul et les bureaux d'aujourd'hui | l'aspect propre à Soul, macOS, GNOME |
| Microsoft | DOS, Windows 3.1, 95, 98, 2000, XP, Vista, 7, 8, 10, 11 |
| Motif | Motif, Solaris (CDE) |
| NeXTSTEP | NeXTSTEP, Window Maker |

Soul les dessine tous lui-même, d'après ces systèmes ; rien n'en est copié.

Trois réglages s'ajoutent à tous les thèmes, dans le même menu :

- **Look** (aspect), ☀ ou ☾ : chaque thème a une face claire et une face sombre. Les programmes qui connaissent ce réglage suivent aussitôt.
- **Night vision** (vision de nuit) : moins de bleu et de vert sur tout l'écran, pour le soir. Cela marche aussi sur un bureau à distance.
  Sur l'écran de l'ordinateur, c'est la carte graphique qui s'en charge ; quelques-unes, surtout dans les machines virtuelles, ne savent pas le faire.
- **Text** (texte), S, M ou L : la taille des mots, dans Soul et dans les programmes qui connaissent ce réglage, comme ceux de GTK.

### Regarder à l'intérieur

`Super+I` montre ce que fait Soul, en mots simples, et trace une ligne autour de la fenêtre sous le pointeur. « A Soul inside this one »,
dans le menu du cercle, ouvre un second bureau dans une fenêtre, pour essayer des choses sans risque pour le vôtre.

![L'inspecteur compte pendant qu'une fenêtre bouge ; puis un second Soul s'ouvre dans le premier](https://raw.githubusercontent.com/congzhangzh/soul-desktop/demo/debug.webp)

### Changer son comportement

Les règles sont en Python et se rechargent quand vous les enregistrez ; vos fenêtres restent ouvertes. Preferences, dans le menu de Soul,
ouvre votre propre fichier, `~/.config/soul/rules.py`. Il part des règles de Soul (`soul rules` les affiche) et ne contient que ce que
vous changez.

![Une ligne est ajoutée à rules.py dans un terminal, et le menu de Soul a aussitôt une nouvelle entrée](https://raw.githubusercontent.com/congzhangzh/soul-desktop/demo/rules.webp)

Pour travailler sur Soul lui-même, pas besoin d'un second Soul : enregistrez le code et appuyez sur `Super+R`, ou choisissez Reload dans
le menu du cercle.

| Vous avez changé | Ce qui l'applique | Vos fenêtres |
|---|---|---|
| `rules.py` | l'enregistrer | restent |
| le dock, les barres, le cercle, les messages, l'inspecteur | l'enregistrer | restent |
| `theme.py` : les thèmes | l'enregistrer | restent |
| `compositor.py` : ce que font les fenêtres, les touches et la vue d'ensemble | `Super+R` | restent |
| `core.c` : le dessin et Wayland | une nouvelle connexion | se ferment |

Un code qui ne se charge pas ne change rien, et un message dit où est l'erreur. Un code qui se charge mais fait autre chose que prévu agit
aussitôt : essayez donc d'abord un grand changement dans un Soul à l'intérieur de celui-ci. Un agent fait la même chose avec
`soul ask '{"do": "reload"}'`.

### Et encore

- **Le cercle**, en haut à droite, concerne Soul lui-même, comme dans la visionneuse d'une machine virtuelle : réduire, agrandir, plein
  écran, quitter, un Soul dans celui-ci.
- **« Is all well? »** dans le menu du cercle, ou `soul doctor`, examine le trousseau de mots de passe, le partage d'écran, le son, les
  programmes X11, la surveillance des fichiers et le code de Soul. Un problème vient avec sa réparation : un clic copie la commande, et
  rien ne s'exécute tout seul.
- **Le partage d'écran** (OBS, appels vidéo) demande un paquet de plus : `sudo apt install xdg-desktop-portal-wlr slurp`.
- **Le glisser-déposer** marche dans un programme et entre programmes, mais pas encore entre un programme X11 et un programme Wayland.
- **Plusieurs écrans :** Monitors… dans le menu de Soul choisit l'écran principal, avec la barre de menus et le dock, et la place des autres.
- **Un verrou :** votre mot de passe système l'ouvre, vérifié par PAM. `SOUL_LOCKED=1 soul session` démarre Soul déjà verrouillé.
- **Dans une fenêtre** d'un autre bureau, Soul a sa propre barre de titre, et le cercle commande aussi cette fenêtre.
  `SOUL_SIZE=1600x900 soul run` fixe sa taille de départ. Cet autre bureau reçoit la touche `Super` en premier : « Take all keys »,
  dans le cercle, la donne à Soul.

## Votre bureau partout avec FreeRDP

Soul a une famille : notre [kit FreeRDP](https://github.com/congzhangzh/rdp-release-kit), un même FreeRDP du serveur au navigateur.
Son **gestionnaire de sessions** démarre Soul quand vous vous connectez et le laisse tourner quand vous partez ; son **serveur shadow**
vérifie votre mot de passe et affiche le bureau. Vous commencez donc sur un ordinateur et continuez sur un autre, et chaque
fenêtre est là où vous l'avez laissée.

<table>
<tr>
<td width="50%" valign="top"><a href="https://congzhangzh.github.io/freerdp-web/#web-sesman-soul"><img src="https://raw.githubusercontent.com/congzhangzh/freerdp-web/main/docs/media/web-sesman-soul.webp" alt="Une connexion démarre Soul, la page est fermée, et la connexion suivante, depuis un écran plus petit, retrouve les deux mêmes fenêtres"></a><br>
<b>Le gestionnaire de sessions : votre bureau vous attend</b></td>
<td width="50%" valign="top"><a href="https://congzhangzh.github.io/freerdp-web/#web-soul"><img src="https://raw.githubusercontent.com/congzhangzh/freerdp-web/main/docs/media/web-soul.webp" alt="Soul dans un navigateur : ouvrir des programmes, écrire, déplacer des fenêtres, regarder une vidéo"></a><br>
<b>Soul dans un navigateur, rien à installer là où vous êtes</b></td>
</tr>
</table>

Cliquez sur une image pour voir le film entier. La même famille montre aussi des ordinateurs Windows et Mac :
[tous les films et la page web](https://congzhangzh.github.io/freerdp-web/).

Sur l'ordinateur Linux à atteindre, avec les paquets de [L'essayer](#lessayer) :

```
sudo apt install pipewire wireplumber libxtst6       # absents d'une Debian sans bureau ; le serveur en a besoin
uv tool install soul-desktop                         # le serveur cherche `soul` dans ~/.local/bin
uvx rdp-kit-server@latest install --mode headless    # le gestionnaire de sessions, qui démarre un bureau si aucun ne tourne
uvx rdp-kit-server@latest desktop soul               # désormais, une connexion ouvre Soul
```

Connectez-vous ensuite au port 3388 avec le mot de passe de votre compte, depuis une application RDP ou la page web. Le serveur
n'écoute que sur cet ordinateur tant que vous n'en décidez pas autrement :
[comment l'atteindre en sécurité](https://github.com/congzhangzh/freerdp-web#connect). N'ouvrez jamais ce port sur Internet.

## L'essayer

```
uvx soul-desktop doctor     # nomme les paquets système qui manquent
uvx soul-desktop run
```

`uvx` vient avec [uv](https://docs.astral.sh/uv/). Pour garder Soul : `uv tool install soul-desktop` ; la commande est ensuite `soul`.

**Il lui faut** Linux x86_64 avec glibc 2.34 ou plus récent et, depuis votre distribution, GTK 4 avec ses liaisons Python
(GLib 2.80 ou plus récent) et quelques petits outils :

```
# Debian 13
sudo apt install python3-gi python3-gi-cairo python3-cairo gir1.2-gtk-4.0 gir1.2-gtk4layershell-1.0 \
    libgtk4-layer-shell0 dbus-daemon dconf-cli grim wtype
```

Les programmes X11 ont aussi besoin de Xwayland : `sudo apt install xwayland`.

**Où Soul fonctionne :** Debian 13 et testing, Ubuntu 26.04 et 26.10, Fedora 44 et 45, openSUSE Tumbleweed et Arch Linux, sur x86_64 ;
Debian, Ubuntu 26.04, Fedora et Tumbleweed aussi sur arm64, à construire depuis les sources. Pas sur Debian 12, Ubuntu 24.04, openSUSE Leap ni Red Hat.

Sur FreeBSD, et sur Debian testing en riscv64, l'essentiel marche aussi, à construire depuis les sources. Debian GNU/Hurd
fait tourner Soul dans une machine virtuelle, avec des [correctifs](https://github.com/congzhangzh/soul-os/tree/main/hurd/patches). [Tous les systèmes, version par version](#où-soul-fonctionne)

Les noms de paquets ci-dessus sont ceux de Debian ; `soul doctor` indique ce qui manque sur le vôtre,
avec la commande qui l'installe.

## Chinois, japonais et coréen

Soul utilise IBus, la méthode de saisie de votre distribution. Installez ce que vous écrivez, puis fermez la session et rouvrez-la une fois :

```
sudo apt install ibus-libpinyin ibus-mozc ibus-hangul fonts-noto-cjk
```

| Langue | Paquet | Signe dans la barre | Vous tapez | Vous obtenez | GTK 4 | foot | Chromium |
|---|---|:-:|---|---|:-:|:-:|:-:|
| Chinois | `ibus-libpinyin` | 中 | nihao | 你好 | ✅ | ✅ | ✅ |
| Japonais | `ibus-mozc` | あ | nihongo | 日本語 | ✅ | ✅ | ✅ |
| Coréen | `ibus-hangul` | 한 | gksrmf | 한글 | ✅ | ✅ | ✅ |

✅ testé sur Debian 13, dans un conteneur ; le coréen avec ces deux réglages, à faire une fois. Sans eux, IBus 1.5.32 avale la barre
d'espace en coréen, et le coréen ne commence qu'après `Shift+Space` :

```
dconf write /org/freedesktop/ibus/engine/hangul/use-event-forwarding false
dconf write /org/freedesktop/ibus/engine/hangul/initial-input-mode "'hangul'"
```

- `Super+Space`, ou un clic sur le signe, passe à la langue installée suivante, puis revient à A, les lettres simples ;
  avec A, aucune touche ne va à IBus.
- Les mots à choisir s'affichent près du curseur. Choisissez avec les touches : la liste ne reçoit aucun clic.
- Soul tient les mots de passe à l'écart d'IBus : dans son propre verrou, et dans tout champ qu'un programme marque comme mot de passe. Il
  ne peut pas reconnaître un champ qui n'est pas marqué.
- `IBUS = False` dans votre `rules.py` désactive tout cela, dès la prochaine session.

## Les touches

| Touches | Ce qu'elles font |
|---|---|
| `Super` seule | la vue d'ensemble : toutes les fenêtres, tous les bureaux ; `Delete` ferme la fenêtre encadrée |
| `Super` + flèches | moitiés, quarts, tout l'écran, réduire |
| `Ctrl+Super+Left`, `Right` | le bureau suivant de ce côté ; avec `Shift`, la fenêtre suit |
| `Super+F`, `M`, `H`, `Q` | la fenêtre active : plein écran, agrandir, réduire, fermer |
| `Super+Tab` | la fenêtre suivante |
| `Super+Return` | un terminal |
| `Super+Space` | la langue suivante : lettres, chinois, japonais, coréen |
| `Super+N` | les messages |
| `Super+L` | verrouiller |
| `Super+I` | l'inspecteur |
| `Super+R` | recharger le code de Soul, vos fenêtres restent |
| les touches de volume | plus fort, moins fort, muet ; un clic sur le haut-parleur de la barre ouvre un curseur |
| `Ctrl+Alt+0` | le cercle, même quand il est caché |

Ce sont des lignes de `rules.py` : vous pouvez les changer.

## Sur un vrai écran, depuis l'écran de connexion

```bash
soul entry | sudo tee /usr/local/share/wayland-sessions/soul.desktop
```

Choisissez ensuite Soul sur l'écran de connexion (dans GDM : la roue dentée, après avoir choisi votre nom). Ctrl+Alt+F1 à F12 changent de
terminal comme d'habitude, et vos fenêtres attendent pendant l'absence de Soul. Avec deux cartes graphiques, `soul gpu` les liste, et
`soul gpu nvidia` choisit celle qui dessine, dès la prochaine connexion. Si vous êtes déjà connecté à un autre bureau, GDM demande
d'abord de fermer celui-là.

## L'écran de connexion de Soul, sur Debian

Le paquet Debian (x86_64) apporte Soul avec son propre écran de connexion. Celui-ci lance aussi les autres bureaux Wayland de
l'ordinateur, GNOME par exemple : les flèches gauche et droite en choisissent un avant la saisie, et votre choix est retenu.

```bash
curl -LO https://github.com/congzhangzh/soul-desktop/releases/latest/download/soul-desktop_amd64.deb
sudo apt install ./soul-desktop_amd64.deb    # apt demande qui doit vous accueillir, s'il y en a un autre
soul dm                                      # qui vous accueille, et qui d'autre est là
soul dm soul                                 # Soul désormais ; s'il n'apparaît pas, le précédent revient
```

`soul dm gdm` revient en arrière, aussi par ssh ou depuis un terminal texte (Ctrl+Alt+F3) quand un écran de connexion est en panne ;
`soul doctor` signale ce qui ne va pas. Une mise à jour de GDM garde votre choix. GNOME ne verrouille son écran que si GDM est
l'écran de connexion.

## Pour les agents et les tests

```
soul headless &
soul ask '{"do": "windows"}'
soul ask '{"do": "tile", "id": 3, "place": "top left"}'     # ou left, maximized, normal, ...
soul ask '{"do": "desktops"}'  # et "desktop": {"x": 2} y va, {"id": 5, "x": 2} y amène une fenêtre, {"place": "new"}
soul ask '{"do": "state"}'     # "watched" : qui enregistre, et quoi
soul ask '{"do": "stats"}'     # les chiffres de l'inspecteur ; "under" : ce qui est sous le pointeur
soul shot now.png
soul key 'hello'
soul log -f                   # ce que Soul et ses parties écrivent ; -a : aussi ce qu'on lui a demandé
soul nest                     # un second Soul dans une fenêtre du premier, pour le débogage
soul in nest shot inner.png   # n'importe quelle commande, pour celui-là
```

Le socket de contrôle n'est ouvert qu'à votre propre utilisateur. **Un agent qui peut l'atteindre peut agir sans vous demander :** ne le
donnez qu'à des programmes de confiance. Une application en bac à sable (Flatpak) ne voit pas ce socket.

## Pas encore là

- Une clôture pour les applications en bac à sable : comme tout programme Wayland ici, elles peuvent encore prendre des images de l'écran,
  lire le presse-papiers et taper du texte.
- Le chinois, le japonais et le coréen dans les programmes X11 : les mots arrivent abîmés, ce n'est donc pas pris en charge. Programmes Qt :
  pas encore essayé.
- Ses propres sons.
- Le dessin par le GPU dans une fenêtre ou par RDP ; sur un vrai écran, c'est déjà le cas.
- Un paquet pour d'autres systèmes que Linux x86_64.

## Le construire

Le dépôt tourne tel quel avec `./soul run` (ou `uv run soul run`) dès que les en-têtes de wlroots 0.20 sont là (`build.sh`). Le paquet :

```
podman run --rm -v .:/soul:ro -v ./dist/core:/out quay.io/pypa/manylinux_2_34_x86_64 /soul/packaging/core.sh
SOUL_CORE_DIR=$PWD/dist/core uv build --wheel
```

## Merci

Soul repose sur le travail de beaucoup de gens.

- **La communauté [FreeRDP](https://www.freerdp.com/)** m'a donné la chance d'essayer des idées et a aidé ce projet à naître. Un merci
  particulier aux mainteneurs, qui prennent soin de toute la communauté. Leurs relectures attentives et leurs conseils m'ont tant appris,
  surtout sur la complexité constante, O(1).
- **Python, Wayland et X** font marcher l'ensemble.
- **[Window Maker](https://www.windowmaker.org/)** : c'est de là que viennent les tuiles carrées du dock. Merci à celles et ceux qui le font vivre.
- **Red Hat, Solaris, SUSE, FreeBSD, Fedora, Arch Linux, Debian et Mac OS X :** je les ai tous essayés au fil des années, dans cet
  ordre, et leurs communautés et leurs manuels m'ont tant appris. C'est la documentation d'Arch que je lis la plupart du temps.
- **KDE et GNOME :** ils débattent, j'écoute, et j'aime les deux, GNOME un peu plus.
- **DOS, avec QBasic, Turbo C et Turbo Pascal :** mes années de hacker, quand j'écrivais de l'assembleur dans `DEBUG.EXE`.
- **Windows 3.2, 95, 98, 2000, Me, XP, 7, 8, 10 et 11** ont aussi fait partie du chemin. Mon préféré est Windows 2000.

## Où Soul fonctionne

Testé le 2027-01-01. « Non pris en charge » est aussi un état : le petit chiffre renvoie à la raison.

| Système | Processeur | Ancienne stable | Stable | Testing, continue |
|---|---|---|---|---|
| **Debian** | x64 | 12 ⛔<sup>1</sup> | 13 ✅ | testing ✅ |
| | arm64 | 12 ⛔<sup>1</sup> | 13 ✅ | testing ✅ |
| | riscv64 | – | – | testing ✅<br><sub>l'essentiel, depuis les sources</sub> |
| **Ubuntu** | x64 | 24.04 LTS ⛔<sup>1</sup> | 26.04 LTS ✅ | 26.10 ✅<br><sub>courte durée</sub> |
| | arm64 | 24.04 LTS ⛔<sup>1</sup> | 26.04 LTS ✅ | – |
| **Fedora** | x64 | 44 ✅ | 45 ✅ | Rawhide ✅ |
| | arm64 | 44 ✅ | 45 ✅ | Rawhide ⛔<sup>2</sup> |
| **openSUSE** | x64 | Leap 16.0 ⛔<sup>1</sup> | Leap 16.1 ⛔<sup>1</sup> | Tumbleweed ✅ |
| | arm64 | Leap 16.0 ⛔<sup>1</sup> | Leap 16.1 ⛔<sup>1</sup> | Tumbleweed ✅ |
| **Arch Linux** | x64 | | | continue ✅ |
| **Red Hat** | x64, arm64 | 9 ⛔<sup>3</sup> | 10 ⛔<sup>1</sup> | CentOS Stream 10 ⛔<sup>1</sup> |
| **FreeBSD** | x64 | 14.5 ✅<br><sub>l'essentiel, depuis les sources</sub> | 15.2 ✅<br><sub>l'essentiel, depuis les sources</sub> | – |
| | arm64 | – | 15.2 ✅<br><sub>l'essentiel, depuis les sources</sub> | – |
| **NetBSD** | x64, arm64 | 10 ⛔<sup>4</sup> | 11.1 ⛔<sup>5</sup> | – |
| **GNU Hurd** | x64 | | | Debian ✅<br><sub>dans une machine virtuelle, avec des [correctifs](https://github.com/congzhangzh/soul-os/tree/main/hurd/patches)</sub> |
| | arm64 | | | ⛔<sup>6</sup> |

✅ Soul marche au complet · ✅ avec « l'essentiel » : les programmes, la saisie et le dock sont testés, et Soul se construit depuis les sources,
sur FreeBSD comme le fait `test/system-bsd.sh` · ✅ avec des « correctifs » : le bureau, la saisie et un terminal marchent, pas les programmes X11
ni le son ; Soul et ce qui se trouve dessous se construisent avec des correctifs, [pas à pas dans Soul OS](https://github.com/congzhangzh/soul-os/blob/main/hurd/README.md) · ⛔ non pris en charge : pas prévu, et plus testé · – non testé · vide : cette version n'existe pas

Pourquoi non pris en charge :

1. ses paquets n'ont pas le « layer shell » de GTK 4, donc ni dock ni barre
2. les programmes GTK s'y arrêtent, cause inconnue
3. son Python, 3.9, est trop ancien
4. ses paquets n'ont pas wlroots
5. GTK 4 s'y arrête, seul le cœur de Soul démarre
6. ses paquets n'ont pas de bibliothèque Wayland

- Debian 13 sur x64 est indispensable : lui seul peut retenir une version. Les autres systèmes sont essayés après chacune. Seul Linux
  sur x64 a un paquet à installer.
- Tout cela a tourné dans des conteneurs, des machines virtuelles ou des émulateurs, sans vrai écran, ni carte graphique, ni son.

## Licence

Apache-2.0. Le paquet contient aussi wlroots, wayland, libxkbcommon, pixman, libdrm et libffi, sous leurs propres licences (de type
MIT), dans `soul_desktop/licenses`.
