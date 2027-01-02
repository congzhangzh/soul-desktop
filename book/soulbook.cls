% soulbook: the class of the Soul books. LuaLaTeX only.
%   \documentclass[lang=en]{soulbook}      lang: en, ja, fr, zh-Hans, zh-Hant
% What it gives:
%   \SoulTitle{..} \SoulSubtitle{..} \SoulEdition{..} \SoulHome{https://..} \SoulNote{..}    then \SoulCover
%   \SoulClosing                          behind the last part
%   \SoulContents                          the contents; the PDF's menu comes by itself
%   \SoulPart{word and number}{name}{one line}
%   \SoulChapter{number}{title}            number may be empty; \SoulLabel{word} changes the small word above it
%   \SoulSection{number}{title}  \SoulSubsection{title}
%   \begin{SoulCode} .. \end{SoulCode}   \begin{SoulFile}{file name} .. \end{SoulFile}   \code{..}  \key{Super+L}
%   \SoulDiagram{tikz picture}{caption}   \SoulSee{text}{https://..}   \SoulTarget{name}   \SoulLists
%   \SoulPicture[width]{file}{caption}     \sidenote{..}
\NeedsTeXFormat{LaTeX2e}
\ProvidesClass{soulbook}[2027/01/02 the Soul books]
\RequirePackage{iftex}\RequireLuaTeX
% nothing about the machine that sets the book goes into the file
\pdfvariable suppressoptionalinfo \numexpr 1+2+4+8+16+32+64+128+256+512\relax
\RequirePackage{kvoptions}
\SetupKeyvalOptions{family=soul,prefix=soul@}
\DeclareStringOption[en]{lang}
\DeclareDefaultOption{\PassOptionsToClass{\CurrentOption}{scrbook}}
\ProcessKeyvalOptions*
\LoadClass[fontsize=10.5pt,twoside=semi,open=any,chapterprefix=false,numbers=noenddot,headings=normal,chapteratlists=0pt]{scrbook}
\RequirePackage[paperwidth=170mm,paperheight=240mm,left=24mm,right=22mm,top=24mm,bottom=26mm,headsep=8mm,footskip=12mm,marginparwidth=15mm,marginparsep=3mm]{geometry}
\RequirePackage{fontspec,xcolor,graphicx,tikz,longtable,booktabs,array,enumitem,xurl,etoolbox,needspace,ragged2e,caption}
\RequirePackage[most]{tcolorbox}
\usetikzlibrary{calc,fadings,shadings,arrows.meta,positioning}

% ---- colours: those of Soul's own locked screen and circle
\definecolor{soulnight}{HTML}{14161F}\definecolor{souldusk}{HTML}{2B3145}\definecolor{soulink}{HTML}{1F1F24}
\definecolor{soulsilver}{HTML}{CDCDD6}\definecolor{soulgrey}{HTML}{6D6D78}\definecolor{soulpaper}{HTML}{F4F4F7}
\definecolor{soulblue}{HTML}{3A4A78}\definecolor{soulwarm}{HTML}{FFE9C9}
\color{soulink}

% ---- language
\newif\ifsoul@cjk \newif\ifsoul@ja
\edef\soul@tmp{\soul@lang}
\def\soul@en{en}\def\soul@japanese{ja}\def\soul@fr{fr}\def\soul@hans{zh-Hans}\def\soul@hant{zh-Hant}
\def\soul@contentsname{Contents}\def\soul@cjkface{}
\ifx\soul@tmp\soul@japanese \soul@cjktrue\soul@jatrue \def\soul@contentsname{目次}\def\soul@cjkface{JP}\fi
\ifx\soul@tmp\soul@hans \soul@cjktrue \def\soul@contentsname{目录}\def\soul@cjkface{SC}\fi
\ifx\soul@tmp\soul@hant \soul@cjktrue \def\soul@contentsname{目錄}\def\soul@cjkface{TC}\fi
\ifx\soul@tmp\soul@fr \def\soul@contentsname{Table des matières}\fi

% ---- typefaces
\setmainfont{Linux Libertine O}[Numbers=Lining]
\setsansfont{Inter}[Scale=0.88]
\setmonofont{JetBrains Mono}[Scale=0.76,Contextuals=AlternateOff]
\newfontfamily\soul@light{Inter Light}[Scale=0.95]
\newfontfamily\soul@lining{Linux Libertine O}[Numbers=Lining]
\ifsoul@cjk
  \RequirePackage[match]{luatexja-fontspec}
  \setmainjfont{Noto Serif CJK \soul@cjkface}[UprightFont=* ,BoldFont=* Bold,Scale=0.92]
  \setsansjfont{Noto Sans CJK \soul@cjkface}[UprightFont=* ,BoldFont=* Medium,Scale=0.90]
  \setmonojfont{Noto Sans Mono CJK \soul@cjkface}[Scale=0.84]
  \newjfontfamily\soul@jlight{Noto Sans CJK \soul@cjkface\space Light}[Scale=0.95]
  \linespread{1.32}\setlength{\parindent}{1\zw}\setlength{\parskip}{0pt plus 1pt}
  \ltjsetparameter{jacharrange={-2,-3,-8}}
\else
  \let\soul@jlight\relax
  \linespread{1.10}\setlength{\parindent}{0pt}\setlength{\parskip}{.55\baselineskip plus 1pt}
  \ifx\soul@tmp\soul@fr\RequirePackage[french]{babel}\frenchsetup{StandardLists=true,SmallCapsFigTabCaptions=false}\else\RequirePackage[english]{babel}\fi
\fi
\RequirePackage{microtype}
\AtBeginDocument{\renewcommand\contentsname{\soul@contentsname}}
\emergencystretch=3em \clubpenalty=9000 \widowpenalty=9000 \raggedbottom

% ---- links and the PDF's menu
\RequirePackage[unicode,hidelinks,linktoc=all,bookmarksnumbered=false]{hyperref}
\RequirePackage{bookmark}
\bookmarksetup{open=true,openlevel=0,depth=3}
\hypersetup{colorlinks=true,linkcolor=soulblue,urlcolor=soulblue,pdfpagemode=UseOutlines,pdfcreator={},pdfproducer={},pdfdisplaydoctitle=true}

% ---- what the book says about itself
\newcommand\SoulTitle[1]{\def\soul@title{#1}\hypersetup{pdftitle={#1}}}
\newcommand\SoulSubtitle[1]{\def\soul@subtitle{#1}\hypersetup{pdfsubject={#1}}}
\newcommand\SoulEdition[1]{\def\soul@edition{#1}}
\newcommand\SoulHome[1]{\def\soul@home{#1}}
\newcommand\SoulNote[1]{\def\soul@note{#1}}
\def\soul@title{}\def\soul@subtitle{}\def\soul@edition{}\def\soul@home{}\def\soul@note{}

% ---- head and foot
\RequirePackage[automark,headsepline=false]{scrlayer-scrpage}
\clearpairofpagestyles
\renewcommand\chaptermark[1]{\markboth{#1}{#1}}\renewcommand\sectionmark[1]{\markright{#1}}
\setkomafont{pageheadfoot}{\normalfont\sffamily\footnotesize\color{soulgrey}}
\setkomafont{pagenumber}{\normalfont\sffamily\footnotesize\color{soulink}}
\lehead{\leftmark}\rohead{\rightmark}\lefoot[\pagemark]{\pagemark}\rofoot[\pagemark]{\pagemark}

% ---- headings
\setkomafont{disposition}{\normalfont\color{soulink}}
\setkomafont{chapter}{\soul@light\soul@jlight\fontsize{25}{31}\selectfont}
\setkomafont{section}{\sffamily\bfseries\fontsize{13.5}{17}\selectfont}
\setkomafont{subsection}{\sffamily\bfseries\normalsize}
\RedeclareSectionCommand[beforeskip=0pt,afterskip=14mm]{chapter}
\RedeclareSectionCommand[beforeskip=7mm plus 1mm,afterskip=2mm]{section}
\RedeclareSectionCommand[beforeskip=5mm plus 1mm,afterskip=1mm]{subsection}
\setcounter{secnumdepth}{-2}\setcounter{tocdepth}{1}
\newcommand\soul@whole{\hyphenpenalty=10000\exhyphenpenalty=10000\relax}
\newcommand\SoulLabel[1]{\def\soul@label{#1}}\def\soul@label{}
\newcommand\soul@star[1]{% a small shooting star, the sign of the book
  \tikz[baseline=-.6ex]{\shade[left color=#1!0!white,right color=#1,shading angle=90] (0,-.12pt) -- (16mm,-.55pt) -- (16mm,.55pt) -- (0,.12pt) -- cycle;\fill[#1] (16mm,0) circle (1.5pt);}}
\renewcommand\chapterlinesformat[3]{\parbox[t]{\textwidth}{\RaggedRight
  {\vspace*{16mm}\soul@star{soulgrey}\par\vspace{5mm}\normalfont\sffamily\small\color{soulgrey}\soul@label\par\vspace{2mm}}\soul@whole #3}}
\newcommand\SoulChapter[2]{\clearpage
  \ifblank{#1}{\let\soul@label\@empty\gdef\soul@head{#2}}{\def\soul@label{#1}\gdef\soul@head{#1\enspace #2}}%
  \addchap[\soul@head]{#2}\markboth{#2}{#2}}
\newcommand\SoulSection[2]{\Needspace{8\baselineskip}%
  \ifblank{#1}{\addsec[#2]{#2}}{\addsec[#1\enspace #2]{\makebox[0pt][r]{\color{soulgrey}\normalfont\sffamily\small #1\hspace{2.5mm}}#2}}\markright{#2}}
\newcommand\SoulSubsection[1]{\Needspace{4\baselineskip}\subsection*{#1}}

% ---- a part: one quiet dark page
\newcommand\SoulPart[3]{\clearpage\thispagestyle{empty}%
  \phantomsection\addcontentsline{toc}{part}{#1\quad #2}%
  \begin{tikzpicture}[remember picture,overlay]
    \shade[top color=souldusk,bottom color=soulnight,shading angle=20] (current page.south west) rectangle (current page.north east);
    \pgfmathsetseed{\numexpr 7+\value{page}\relax}
    \foreach \i in {1,...,70}{\pgfmathsetmacro\sx{17*rnd}\pgfmathsetmacro\sy{24*rnd}\pgfmathsetmacro\sr{.2+.5*rnd*rnd}\pgfmathsetmacro\so{.15+.6*rnd}
      \fill[white,opacity=\so] ($(current page.south west)+(\sx,\sy)$) circle (\sr pt);}
    \node[anchor=west,text width=118mm,align=left,text=white] at ($(current page.west)+(24mm,22mm)$)
      {{\sffamily\small\color{soulsilver}#1}\\[4mm]{\soul@light\soul@jlight\fontsize{30}{37}\selectfont\soul@whole #2}\\[7mm]{\normalfont\large\color{soulsilver}#3}};
  \end{tikzpicture}\clearpage}

% behind the last part: what follows belongs to the whole book again
\newcommand\SoulClosing{\clearpage\addtocontents{toc}{\protect\addvspace{6mm}}\bookmarksetup{startatroot}}

% ---- the cover
\newcommand\SoulCover{\begin{titlepage}\thispagestyle{empty}\null
  \begin{tikzpicture}[remember picture,overlay]
    \coordinate (o) at (current page.south west);
    \shade[top color=soulnight,bottom color=souldusk] (o) rectangle (current page.north east);
    \pgfmathsetseed{2027}
    \foreach \i in {1,...,190}{\pgfmathsetmacro\sx{17*rnd}\pgfmathsetmacro\sy{8+16*rnd}\pgfmathsetmacro\sr{.22+.75*rnd*rnd*rnd}\pgfmathsetmacro\so{min(.95,(.22+.8*rnd)*(\sy-6)/15)}
      \fill[white,opacity=\so] ($(o)+(\sx,\sy)$) circle (\sr pt);}
    % the star falls into the circle: a short light, and what stays of it
    \coordinate (c) at ($(o)+(10.9,13.2)$);\coordinate (s) at ($(o)+(1.0,22.9)$);
    \foreach \k in {1,...,26}{\pgfmathsetmacro\q{.0042*(27-\k)}\fill[soulsilver,opacity=\q] (c) circle ({1.02cm+\k*.055cm});}
    \foreach \k in {0,...,79}{\pgfmathsetmacro\a{\k/80}\pgfmathsetmacro\b{(\k+1.15)/80}
      \pgfmathsetmacro\w{.15+2.3*\a*\a}\pgfmathsetmacro\v{.95*\a*\a}
      \draw[soulwarm,line width=\w pt,opacity=\v] ($(s)!\a!(c)$) -- ($(s)!\b!(c)$);}
    \shade[inner color=white,outer color=soulgrey,shading=ball,ball color=soulsilver] (c) circle (.98cm);
    \draw[soulsilver,line width=.5pt] (c) circle (.98cm);
    \node[anchor=south west,inner sep=0,text=white] at ($(o)+(2.4,6.1)$) {\soul@light\soul@jlight\fontsize{45}{50}\selectfont\soul@title};
    \node[anchor=north west,inner sep=0,text width=112mm,align=left,text=soulsilver] at ($(o)+(2.45,5.35)$) {\normalfont\large\soul@subtitle};
    \node[anchor=south west,inner sep=0,text=soulsilver] at ($(o)+(2.45,1.5)$) {\normalfont\sffamily\footnotesize\soul@edition};
  \end{tikzpicture}\end{titlepage}\bookmark[page=1,level=0]{\soul@title}%
  \clearpage\thispagestyle{empty}\null\vfill
  {\RaggedRight\small\color{soulgrey}{\color{soulink}\soul@title}\quad\soul@edition\par\medskip\soul@note\par\medskip\expandafter\url\expandafter{\soul@home}\par}\clearpage}

% ---- contents
\newcommand\SoulContents{{\hypersetup{linkcolor=soulink}\SoulLabel{}\phantomsection\bookmark[dest=soul-contents,level=0]{\contentsname}\hypertarget{soul-contents}{}\tableofcontents}\clearpage}
\DeclareTOCStyleEntry[beforeskip=5mm plus 1mm,entryformat=\normalfont\sffamily\color{soulgrey},pagenumberformat=\normalfont\sffamily\color{soulgrey},linefill=\hfill]{tocline}{part}
\DeclareTOCStyleEntry[beforeskip=2mm plus .5mm,entryformat=\normalfont\sffamily\bfseries,pagenumberformat=\normalfont\sffamily,linefill=\hfill]{tocline}{chapter}
\DeclareTOCStyleEntry[beforeskip=0pt,indent=6mm,entryformat=\normalfont\small,pagenumberformat=\normalfont\sffamily\footnotesize\color{soulgrey},linefill=\hfill]{tocline}{section}

% ---- figures and tables: numbered through the whole book, each with its list
\newcommand\SoulBoth[1]{\gdef\soul@both{#1}}\SoulBoth{Figures and tables}
\newcommand\SoulWords[5]{\gdef\soul@figs{#1}\gdef\soul@tabs{#2}\gdef\soul@inpart{#3}\gdef\soul@see{#4}\gdef\soul@sibling{#5}}
\SoulWords{Figures}{Tables}{In this part}{See also}{}
\counterwithout{figure}{chapter}\counterwithout{table}{chapter}
\captionsetup{font={sf,footnotesize,color=soulgrey},labelfont={bf,color=soulink},labelsep=quad,justification=raggedright,singlelinecheck=false,skip=2.5mm}
\captionsetup[longtable]{skip=1.5mm,position=top}
\AtBeginDocument{\renewcommand\figurename{\soul@figname}\renewcommand\tablename{\soul@tabname}}
\newcommand\SoulNames[2]{\gdef\soul@figname{#1}\gdef\soul@tabname{#2}}\SoulNames{Figure}{Table}
\RequirePackage{adjustbox}
\newcommand\SoulDiagram[2]{\begin{figure}[htbp]\centering\begin{adjustbox}{max width=\linewidth}#1\end{adjustbox}\par\caption{#2}\end{figure}}
\newcommand\SoulLists{{\hypersetup{linkcolor=soulink}\renewcommand\listfigurename{\soul@figs}\renewcommand\listtablename{\soul@tabs}%
  \addchap[\soul@both]{\soul@both}%
  \SoulSubsection{\soul@figs}\@starttoc{lof}\SoulSubsection{\soul@tabs}\@starttoc{lot}}\clearpage}
\DeclareTOCStyleEntry[indent=0pt,entryformat=\normalfont\small,pagenumberformat=\normalfont\sffamily\footnotesize\color{soulgrey},linefill=\hfill]{tocline}{figure}
\DeclareTOCStyleEntry[indent=0pt,entryformat=\normalfont\small,pagenumberformat=\normalfont\sffamily\footnotesize\color{soulgrey},linefill=\hfill]{tocline}{table}
% the small menu of one part: \SoulMenu{ \SoulMenuChapter{word}{title}{target} \SoulMenuSection{number}{title}{target} .. }
\newcommand\SoulMenu[1]{\thispagestyle{plain}{\RaggedRight\parskip=0pt\parindent=0pt\vspace*{10mm}{\usekomafont{section}\soul@inpart\par}\vspace{5mm}#1\par}\clearpage}
\newcommand\SoulMenuChapter[3]{\par\Needspace{3\baselineskip}\vspace{3mm}{\sffamily\footnotesize\color{soulgrey}#1}\par\nobreak\vspace{.3mm}{\sffamily\bfseries\hyperlink{#3}{\color{soulink}#2}}\hfill\soul@pageof{#3}\par\nobreak}
\newcommand\SoulMenuSection[3]{\par\hangindent=8mm\makebox[8mm][l]{\color{soulgrey}\sffamily\footnotesize#1}\hyperlink{#3}{\color{soulink}#2}\par}
\newcommand\SoulTarget[1]{\hypertarget{#1}{}\label{#1}}\newcommand\soul@pageof[1]{{\normalfont\sffamily\footnotesize\color{soulgrey}\pageref*{#1}}}
% a pointer to the sibling book, or to anything beside this one
\newcommand\SoulSee[2]{\begin{tcolorbox}[enhanced,colback=soulpaper,colframe=soulpaper,boxrule=0pt,arc=1.5pt,borderline west={1.2pt}{0pt}{soulblue},left=4mm,top=2mm,bottom=2mm,before skip=4mm,after skip=5mm]
  {\sffamily\footnotesize\color{soulgrey}\soul@see}\par #1: \url{#2}\end{tcolorbox}}

% ---- pieces of the text
\newcommand\SoulState[1]{{\RaggedRight\small\color{soulgrey}#1\par}\vspace{3mm}}
\newcommand\code[1]{{\ttfamily\hyphenchar\font=-1 #1}}
\newcommand\key[1]{\tcbox[on line,size=tight,left=2.2pt,right=2.2pt,top=1.6pt,bottom=1.6pt,arc=2pt,boxrule=.4pt,colback=soulpaper,colframe=soulsilver]{\sffamily\footnotesize #1}}
\tcbset{soulcode/.style={listing only,breakable,enhanced,colback=soulpaper,colframe=soulpaper,boxrule=0pt,arc=1.5pt,left=3mm,right=2mm,top=1.5mm,bottom=1.5mm,
  borderline west={1.2pt}{0pt}{soulsilver},before skip=3mm,after skip=4mm,
  listing options={basicstyle=\ttfamily\footnotesize,columns=fullflexible,keepspaces=true,breaklines=true,breakatwhitespace=false,breakindent=6mm,showstringspaces=false,upquote=true,aboveskip=0pt,belowskip=0pt}}}
\newtcblisting{SoulCode}{soulcode}
\newtcblisting{SoulFile}[1]{soulcode,title={\sffamily\footnotesize\detokenize{#1}},coltitle=soulgrey,colbacktitle=soulpaper,toptitle=1.8mm,bottomtitle=0mm,titlerule=0mm,top=.4mm}
\newcommand\SoulPicture[3][\linewidth]{\begin{figure}[htbp]\centering\includegraphics[width=#1,height=.55\textheight,keepaspectratio]{#2}\par\caption{#3}\end{figure}}
\newcommand\sidenote[1]{\marginpar{\RaggedRight\sffamily\scriptsize\color{soulgrey}#1}}
\setlist{leftmargin=*,itemsep=.35\baselineskip,parsep=0pt,topsep=.3\baselineskip}
\setlist[itemize,1]{label={\color{soulgrey}\textbullet}}
\setlength{\LTpre}{3mm}\setlength{\LTpost}{4mm}\setlength{\tabcolsep}{2mm}\setlength{\heavyrulewidth}{.7pt}\setlength{\lightrulewidth}{.35pt}
\renewcommand\arraystretch{1.18}
\newcolumntype{S}[1]{>{\raggedright\soul@whole\arraybackslash\hspace{0pt}}p{#1}}
