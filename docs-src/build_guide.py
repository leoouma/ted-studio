import os
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.lib import colors
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.enums import TA_LEFT, TA_CENTER
from reportlab.platypus import (BaseDocTemplate, PageTemplate, Frame, Paragraph, Spacer, Image, Table,
                                TableStyle, PageBreak, KeepTogether, NextPageTemplate, CondPageBreak)
from reportlab.platypus.tableofcontents import TableOfContents
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from PIL import Image as PILImage

FD = '/usr/share/fonts/truetype/dejavu/'
LD = '/usr/share/fonts/truetype/liberation/'
pdfmetrics.registerFont(TTFont('Sans', LD + 'LiberationSans-Regular.ttf'))
pdfmetrics.registerFont(TTFont('Sans-Bold', LD + 'LiberationSans-Bold.ttf'))
pdfmetrics.registerFont(TTFont('Sans-Oblique', LD + 'LiberationSans-Italic.ttf'))
pdfmetrics.registerFont(TTFont('Mono', FD + 'DejaVuSansMono.ttf'))
pdfmetrics.registerFont(TTFont('Sym', FD + 'DejaVuSans.ttf'))
from reportlab.pdfbase.pdfmetrics import registerFontFamily
registerFontFamily('Sans', normal='Sans', bold='Sans-Bold', italic='Sans-Oblique', boldItalic='Sans-Bold')

ACC = colors.HexColor('#0E7C66'); ACC_L = colors.HexColor('#E5F3EF'); TXT = colors.HexColor('#161A23')
MUT = colors.HexColor('#6B7280'); BRD = colors.HexColor('#E3E6EE'); WARNC = colors.HexColor('#B45309')
WARN_L = colors.HexColor('#FEF3E2')
SHOTS = '/tmp/shots15/'
VERSION = '1.6'
ICON = '/home/user/app/TedStudio/tedstudio/assets/icon_256.png'
OUT = '/home/user/guide/out/TED Studio User Guide.pdf'

ss = {}
ss['body'] = ParagraphStyle('body', fontName='Sans', fontSize=9.6, leading=14.2, textColor=TXT, spaceAfter=6)
ss['h1'] = ParagraphStyle('h1', fontName='Sans-Bold', fontSize=19, leading=24, textColor=TXT, spaceBefore=4, spaceAfter=10)
ss['h2'] = ParagraphStyle('h2', fontName='Sans-Bold', fontSize=12.5, leading=17, textColor=ACC, spaceBefore=10, spaceAfter=5)
ss['h3'] = ParagraphStyle('h3', fontName='Sans-Bold', fontSize=10.2, leading=14, textColor=TXT, spaceBefore=6, spaceAfter=3)
ss['bul'] = ParagraphStyle('bul', parent=ss['body'], leftIndent=14, bulletIndent=3, spaceAfter=3)
ss['cap'] = ParagraphStyle('cap', fontName='Sans-Oblique', fontSize=8.2, leading=11, textColor=MUT, alignment=TA_CENTER, spaceAfter=10)
ss['cell'] = ParagraphStyle('cell', fontName='Sans', fontSize=8.6, leading=11.5, textColor=TXT)
ss['cellb'] = ParagraphStyle('cellb', parent=ss['cell'], fontName='Sans-Bold')
ss['mono'] = ParagraphStyle('mono', fontName='Mono', fontSize=8.3, leading=11.5, textColor=TXT)
ss['note'] = ParagraphStyle('note', parent=ss['body'], fontSize=9, leading=13, spaceAfter=0)
ss['toc1'] = ParagraphStyle('toc1', fontName='Sans', fontSize=10.5, leading=17, leftIndent=8)
ss['toc2'] = ParagraphStyle('toc2', fontName='Sans', fontSize=9, leading=13, leftIndent=26, textColor=MUT)

W = A4[0] - 40 * mm


class Doc(BaseDocTemplate):
    def __init__(self, fn):
        super().__init__(fn, pagesize=A4, leftMargin=20 * mm, rightMargin=20 * mm, topMargin=20 * mm,
                         bottomMargin=18 * mm, title='TED Studio %s — User Guide' % VERSION, author='TED Studio',
                         subject='PES 2021 team file editor and builder')
        fr = Frame(self.leftMargin, self.bottomMargin, self.width, self.height, id='f')
        self.addPageTemplates([PageTemplate('cover', [fr], onPage=self.cover_bg),
                               PageTemplate('body', [fr], onPage=self.deco)])

    def cover_bg(self, c, d):
        c.saveState()
        c.setFillColor(ACC)
        c.rect(0, A4[1] - 118 * mm, A4[0], 118 * mm, fill=1, stroke=0)
        c.drawImage(ICON, 20 * mm, A4[1] - 50 * mm, 24 * mm, 24 * mm, mask='auto')
        c.setFillColor(colors.white)
        c.setFont('Sans-Bold', 34)
        c.drawString(20 * mm, A4[1] - 72 * mm, 'TED Studio')
        c.setFont('Sans', 15)
        c.drawString(20 * mm, A4[1] - 84 * mm, 'User Guide  ·  version %s' % VERSION)
        c.setFont('Sans', 10.5)
        c.drawString(20 * mm, A4[1] - 96 * mm, 'Create, edit and batch-build PES 2021 team files (.ted)')
        c.drawString(20 * mm, A4[1] - 102 * mm, 'Built for the Kenyan Premier League 2026/27 option files')
        c.setFillColor(MUT)
        c.setFont('Sans', 8.5)
        c.drawString(20 * mm, 14 * mm, 'December 2026  ·  Unofficial tool, not affiliated with Konami. Back up your files before importing anything into the game.')
        c.restoreState()

    def deco(self, c, d):
        c.saveState()
        c.setStrokeColor(BRD)
        c.setLineWidth(0.6)
        c.line(20 * mm, A4[1] - 13 * mm, A4[0] - 20 * mm, A4[1] - 13 * mm)
        c.setFont('Sans', 7.8)
        c.setFillColor(MUT)
        c.drawString(20 * mm, A4[1] - 11 * mm, 'TED Studio %s  ·  User Guide' % VERSION)
        c.drawRightString(A4[0] - 20 * mm, 10 * mm, 'Page %d' % d.page)
        c.setFillColor(ACC)
        c.rect(20 * mm, 9.2 * mm, 8 * mm, 1.6 * mm, fill=1, stroke=0)
        c.restoreState()

    def afterFlowable(self, f):
        if isinstance(f, Paragraph) and getattr(f, '_toc', None) is not None:
            lvl = f._toc
            txt = f.getPlainText()
            key = 'h%d-%d' % (lvl, id(f))
            self.canv.bookmarkPage(key)
            self.canv.addOutlineEntry(txt, key, level=lvl, closed=False)
            self.notify('TOCEntry', (lvl, txt, self.page, key))


story = []
_sec = [0]


def H1(t):
    _sec[0] += 1
    p = Paragraph('%d. %s' % (_sec[0], t), ss['h1'])
    p._toc = 0
    story.append(CondPageBreak(60 * mm))
    story.append(p)


def H2(t):
    p = Paragraph(t, ss['h2'])
    p._toc = 1
    story.append(CondPageBreak(30 * mm))
    story.append(p)


def H3(t):
    story.append(Paragraph(t, ss['h3']))


def P(t):
    story.append(Paragraph(t, ss['body']))


def B(items):
    for it in items:
        story.append(Paragraph(it, ss['bul'], bulletText='•'))
    story.append(Spacer(1, 3))


def N(items, start=1):
    for i, it in enumerate(items):
        story.append(Paragraph(it, ss['bul'], bulletText='%d.' % (i + start)))
    story.append(Spacer(1, 3))


def IMG(name, cap, w=W):
    path = SHOTS + name + '.png'
    iw, ih = PILImage.open(path).size
    h = w * ih / iw
    if h > 150 * mm:
        h = 150 * mm
        w = h * iw / ih
    img = Image(path, width=w, height=h)
    t = Table([[img]], colWidths=[w + 2])
    t.setStyle(TableStyle([('BOX', (0, 0), (-1, -1), 0.6, BRD), ('LEFTPADDING', (0, 0), (-1, -1), 1),
                           ('RIGHTPADDING', (0, 0), (-1, -1), 1), ('TOPPADDING', (0, 0), (-1, -1), 1),
                           ('BOTTOMPADDING', (0, 0), (-1, -1), 1)]))
    story.append(KeepTogether([t, Spacer(1, 3), Paragraph(cap, ss['cap'])]))


def BOX(title, text, kind='tip'):
    bg, fg = (ACC_L, ACC) if kind == 'tip' else (WARN_L, WARNC)
    t = Table([[Paragraph('<font color="%s"><b>%s</b></font>  %s' % (fg.hexval().replace('0x', '#'), title, text), ss['note'])]],
              colWidths=[W])
    t.setStyle(TableStyle([('BACKGROUND', (0, 0), (-1, -1), bg), ('LEFTPADDING', (0, 0), (-1, -1), 9),
                           ('RIGHTPADDING', (0, 0), (-1, -1), 9), ('TOPPADDING', (0, 0), (-1, -1), 7),
                           ('BOTTOMPADDING', (0, 0), (-1, -1), 7), ('LINEBEFORE', (0, 0), (0, -1), 2.5, fg)]))
    story.append(Spacer(1, 2))
    story.append(t)
    story.append(Spacer(1, 8))


def TBL(rows, widths, head=True):
    data = [[Paragraph(str(c), ss['cellb'] if (head and r == 0) else ss['cell']) for c in row] for r, row in enumerate(rows)]
    t = Table(data, colWidths=[w * W for w in widths], repeatRows=1 if head else 0)
    st = [('GRID', (0, 0), (-1, -1), 0.4, BRD), ('VALIGN', (0, 0), (-1, -1), 'TOP'),
          ('LEFTPADDING', (0, 0), (-1, -1), 5), ('RIGHTPADDING', (0, 0), (-1, -1), 5),
          ('TOPPADDING', (0, 0), (-1, -1), 3.5), ('BOTTOMPADDING', (0, 0), (-1, -1), 3.5)]
    if head:
        st.append(('BACKGROUND', (0, 0), (-1, 0), ACC_L))
    for r in range(1 if head else 0, len(rows)):
        if r % 2 == 0:
            st.append(('BACKGROUND', (0, r), (-1, r), colors.HexColor('#FAFBFD')))
    t.setStyle(TableStyle(st))
    story.append(t)
    story.append(Spacer(1, 8))


# ================================================================ cover + contents
story.append(Spacer(1, 128 * mm))
story.append(Paragraph('What this guide covers', ss['h2']))
story.append(Paragraph('Installing and starting TED Studio, every screen and button, how ratings, player IDs, '
                       'faces and lineups are worked out, the batch builder that produces a whole season, '
                       'step-by-step workflows and a troubleshooting section.', ss['body']))
story.append(NextPageTemplate('body'))
story.append(PageBreak())
story.append(Paragraph('Contents', ss['h1']))
toc = TableOfContents()
toc.levelStyles = [ss['toc1'], ss['toc2']]
toc.dotsMinLevel = 0
story.append(toc)
story.append(PageBreak())

# ================================================================ 1 intro
H1('Introduction')
P('TED Studio is a light desktop program for Windows that creates and edits <b>PES 2021 team export files</b> '
  '(<b>.ted</b>). It was built around the Kenyan Premier League option files: it can rebuild every club of a new '
  'season from the previous season\'s files and an up-to-date roster, and it lets you fine-tune any single team '
  'afterwards: names, shirt numbers, positions, ratings, skills, faces, captain and set-piece takers.')
H2('What a .ted file is')
P('A .ted file is one team exported from PES 2021 (14,820 bytes). It holds the club name and short name, '
  'stadium, coach, kits, the tactics and formation, and up to <b>40 players</b>, each with an ID, names, '
  'position, physical details, stats, skills and a face block. The file is scrambled with a checksum; TED Studio '
  'unscrambles it when it opens a file and scrambles it again when it saves, so the game accepts it. '
  'A <b>.ced</b> file holds a competition (its name and logo file name); TED Studio copies those for a new season.')
H2('What TED Studio does')
B(['Opens a whole season folder and lists every team file in it.',
   'Edits players: names, shirt name, number, position, rating, age, height, weight, nationality, stronger foot, '
   'skin tone, player ID, all 25 stats, position proficiency, 41 skill cards, 7 COM styles, playing style and condition.',
   'Imports a squad from a CSV or Excel roster, or from text pasted from a web page or spreadsheet.',
   'Sets rating targets per position group and a team OVR in one step.',
   'Gives players their own faces so team-mates no longer look identical in the game.',
   'Previews the starting XI on a pitch and picks captain and set-piece takers.',
   'Checks a team for problems before you save (duplicate shirt numbers, ID clashes, squad size and more).',
   'Batch-builds a whole season and writes the player ID registry and competition files.',
   'Imports PNG kits into the team\'s kit slots and shows them on a 3D player.',
   'Shows the club badge and sets nationalities from a roster file, for one team or the whole season.',
   'Explains every button: hover over a button, tab or chip to see what it does.',
   'Converts kits, badges and other textures between PNG, DDS and FTEX, the format the game reads.',
   'Runs in English, Spanish, French or Portuguese, in light or dark colours.',
   'Exports teams to CSV or JSON and can decrypt or encrypt a .ted for hex editing.'])
H2('Engines: Python and Rust')
P('The interface is written in Python (tkinter, included with Python). A small Rust module called '
  '<b>tedfast</b> does the scrambling and the season-wide player-ID scans natively, which is about 35 times faster '
  'for scans. If the Rust module cannot load on a PC, TED Studio falls back to pure Python and works the same way. '
  'The status bar at the bottom of the window says which engine is active.')
H2('New in this version')
TBL([['Version', 'What changed'],
     ['1.6', '<b>Texture converter</b> (PNG, DDS and FTEX); the program in <b>English, Español, Français and Português</b>; '
             '<b>dark mode</b>; kits and badges can be imported from DDS and FTEX as well as PNG.'],
     ['1.5', 'Tooltips: hover over any button, tab, checkbox, stat chip, the badge or a kit control to see what it does.'],
     ['1.4', '<b>TED Studio.exe</b> starts the program (no console window); <b>Create desktop shortcut.bat</b>; a new '
             'app icon; Magical Kenya and Made in Kenya logos at the bottom right; the status bar stays visible on small screens.'],
     ['1.3', 'Nationalities from a roster file (one team or the whole season) and the team badge preview.']],
    [0.14, 0.86])
P('The full list of changes since 1.0 is in the appendix (Version history).')

# ================================================================ 2 install
H1('Installing and starting')
H2('Requirements')
TBL([['Item', 'Needed?', 'Notes'],
     ['Windows 10 or 11, 64-bit', 'Yes', 'Linux and macOS also work with Python 3 and tkinter.'],
     ['Python 3.8 or newer', 'Yes', 'From python.org. During setup tick "Add python.exe to PATH". tkinter is included.'],
     ['openpyxl', 'Only for Excel rosters', 'Install once with: <font name="Mono">pip install openpyxl</font>. CSV works without it.'],
     ['Rust toolchain', 'No', 'Only to rebuild the tedfast module yourself (see the appendix).']],
    [0.28, 0.2, 0.52])
H2('Folder layout')
P('TED Studio lives in <b>KPL Squads\\TedStudio</b>. All paths in its settings are relative to the '
  '<b>KPL Squads</b> folder, so the whole folder can be moved or copied to another PC.')
TBL([['Path', 'What it is'],
     ['TED Studio.exe', 'Double-click to start the program. It finds Python by itself and opens no console window.'],
     ['Create desktop shortcut.bat', 'Run once to put a TED Studio shortcut (with the app icon) on your desktop.'],
     ['TedStudio.pyw', 'Starts the program from Python directly, if you prefer that to the .exe.'],
     ['teams_config.json', 'Batch-build settings: folders, roster file, per-team targets, fixed ratings, forced IDs.'],
     ['settings.json', 'Created on first run: last season folder, auto-pick choice, donor folder, language, colours and converter settings.'],
     ['tedstudio\\', 'The program: tedcore.py (file format), fields.py (extra fields, faces), batch.py, app.py, texconv.py (textures).'],
     ['tedstudio\\locale\\', 'The Spanish, French and Portuguese texts (es.json, fr.json, pt.json).'],
     ['tedstudio\\native\\tedfast.pyd', 'The prebuilt Rust module for 64-bit Windows.'],
     ['tedstudio\\assets\\', 'The app icon and the Magical Kenya and Made in Kenya logos.'],
     ['rust\\tedfast\\', 'Source code of the Rust module; build_rust.bat rebuilds it.'],
     ['rust\\launcher\\', 'Source code of TED Studio.exe; build_launcher.bat rebuilds it.'],
     ['README.md, CHANGELOG.md, this guide', 'Documentation and the list of changes in each version.']],
    [0.36, 0.64])
H2('Starting the program')
N(['Open <b>KPL Squads\\TedStudio</b>.',
   'Double-click <b>TED Studio.exe</b>. The first time, Windows SmartScreen may warn that the program is not '
   'signed: choose <i>More info</i>, then <i>Run anyway</i>. If Python is missing, a message says where to get it.',
   'Optional: double-click <b>Create desktop shortcut.bat</b> once to start TED Studio from the desktop. You can also '
   'pin the running program to the taskbar.',
   'On first start TED Studio opens the output season folder named in teams_config.json '
   '(Kenyan Premier League 2026-2027). Later it reopens the last season folder you used.',
   'Check the status bar: "Rust tedfast … engine active" means the fast engine loaded.'])
BOX('Updating from an older version.', 'Copy the new files over the old TedStudio folder. Your teams_config.json and '
    'settings.json are kept. The old <i>Launch TED Studio.bat</i> is no longer needed and can be deleted.')
BOX('Tip.', 'On screens 768 pixels high or smaller, the window opens maximised so every panel fits. '
            'The player panel on the right scrolls if it is taller than the window.')

# ================================================================ 3 tour
H1('A tour of the main window')
IMG('01_main', 'The main window with Gor Mahia loaded.')
TBL([['Area', 'What it does'],
     ['Top bar', 'Language (<b>EN</b>, ES, FR, PT), the <font name="Sym">☾ / ☀</font> button for dark or light colours, the <b>Tools</b> menu, '
                 '<b>Textures…</b> (the texture converter), <b>Open season folder</b>, <b>Open .ted</b> and <b>Batch build season</b>.'],
     ['Season sidebar (left)', 'Every team file in the open season folder. Click a team to open it. '
                               'Type in <i>Filter teams</i> to narrow the list.'],
     ['Team header', 'Team name (a dot after it means unsaved changes), team ID, stadium, coach and file name. '
                     'Buttons: Import roster, Export CSV, Revert, Save as, Save.'],
     ['Name and Short', 'The club\'s full name (up to 69 characters) and 3-letter short name. Press Enter to apply.'],
     ['Stat chips', 'Players (out of 40), team OVR (average rating of the whole squad), GK/DEF/MID/FWD averages '
                    'and the result of the checks.'],
     ['Tabs', 'Squad, Lineup preview, Ratings, Team &amp; set pieces, Faces, Kits, Validation.'],
     ['Status bar (bottom)', 'The last action and messages, such as "Saved gormahia27.ted". The Magical Kenya and '
                             'Made in Kenya logos sit at its right end.']],
    [0.25, 0.75])
H2('Tooltips')
P('Rest the mouse on any button, tab, checkbox or stat chip for about half a second and a short note explains '
  'what it does. The badge, the team filter, the kit controls and the 3D preview have notes too. The note '
  'disappears when the mouse moves away or you click.')
IMG('23_tooltip', 'The tooltip for Save.')
H2('Keyboard shortcuts')
TBL([['Keys', 'Action'], ['Ctrl+S', 'Save the open team'], ['Ctrl+O', 'Open a .ted file'],
     ['Enter (in a player field)', 'Apply the player changes'], ['Delete (in the squad list)', 'Remove the selected player'],
     ['Double-click a player', 'Open the full attributes window']], [0.4, 0.6])

# ================================================================ 4 open/save
H1('Opening and saving teams')
H2('Opening')
B(['<b>Open season folder…</b> picks a folder that contains one sub-folder per team (for example '
   '<i>Kenyan Premier League 2026-2027</i>). All .ted files one level down appear in the sidebar.',
   '<b>Open .ted…</b> opens any single team file, for instance one from another league.',
   'If the open team has unsaved changes, TED Studio asks whether to save before switching teams.'])
H2('Saving')
B(['<b>Save</b> (Ctrl+S) writes the team back to its file. Before writing, the checks run; if there are '
   'errors you are told what they are and can still choose to save.',
   'The first time a file is overwritten, TED Studio keeps a copy next to it named <i>file.ted.bak</i>. '
   'Later saves leave that first backup untouched, so it always holds the original.',
   '<b>Save as…</b> writes to a new file name, for example to keep two versions of a team.',
   '<b>Revert</b> throws away unsaved changes and reloads the file from disk.',
   'Saving is safe to repeat: a file that is opened and saved without changes stays byte-for-byte identical.'])
BOX('Import into PES.', 'Copy the saved .ted files to the place your editing tool or PES 2021 expects them, '
                        'then import them as you did for previous seasons. Keep a backup of your save data first.', 'warn')

# ================================================================ 5 squad
H1('The Squad tab')
IMG('02_squad_selected', 'Squad list with Alpha Chris Onyango selected; his details are in the panel on the right.')
H2('The squad list')
TBL([['Column', 'Meaning'],
     ['#', 'Shirt number.'], ['Player', 'Full name as stored in the file.'], ['Pos', 'Registered position (GK, CB, LB … CF).'],
     ['Rating', 'TED Studio\'s rating: the average of the stats that matter for the player\'s position (section 7).'],
     ['Est. OVR', 'An estimate of the overall shown in the game. PES works this out itself; the estimate '
                  '(borrowed from TED Tool) is usually within 2-3 points.'],
     ['Age, Nation', 'Age and nationality.'],
     ['Face', '<i>own</i> = a unique face; <i>shared</i> = the same face as two or more team-mates; '
              '<i>generic</i> = a blank game body (section 10).'],
     ['Player ID', 'The ID the game uses to identify the player.']],
    [0.2, 0.8])
P('Row colours help you scan ratings: <font color="#A16207"><b>gold</b></font> for 72 and above, '
  '<font color="#0E7C66"><b>green</b></font> for 68-71, grey below 58. Click a column heading to sort the squad '
  'by that column. Sorting changes the order in which players are stored, which is harmless.')
H2('The player panel')
TBL([['Field', 'Notes'],
     ['Full name', 'Stored in capitals. Changing it marks the name as edited, so the game shows your name.'],
     ['Shirt name', 'Printed on the back of the club shirt. Leave it empty to use the last word of the full name.'],
     ['Shirt number', '1-99, unique within the team.'],
     ['Position', 'Changing it also resets position proficiency to A for the new position only; '
                  'adjust others in the attributes window.'],
     ['Rating', 'Type a target; all outfield stats (or all goalkeeper stats for a GK) move up or down together until '
                'the rating matches. Stats stay between 40 and 99.'],
     ['Age, Height, Weight', 'Age 15-50, height 140-210 cm, weight 40-150 kg.'],
     ['Nationality', 'Choose from the PES country list (Kenya, Uganda, Tanzania …) or type the name.'],
     ['Stronger foot', 'Right or Left.'],
     ['Skin tone (0-15)', 'Part of the face block. Players in the 2021 KPL files use 5, 6, 13 and 14.'],
     ['Player ID', 'Change only if you know why: IDs must be unique across the whole season.']],
    [0.24, 0.76])
P('Press <b>Apply changes</b> (or Enter) to store the edits in the open team. Nothing is written to disk until you save.')
H2('Squad buttons')
TBL([['Button', 'What it does'],
     ['Stats, skills &amp; positions…', 'Opens the full attributes window (section 6).'],
     ['Add player', 'Adds a player copied from a team-mate in the same position group, with a new unused ID and the '
                    'first free shirt number. Rename him and set his details.'],
     ['Duplicate', 'Copies the selected player with a new ID and number.'],
     ['Move up / Move down', 'Changes the player\'s place in the list.'],
     ['Sort squad', 'Orders the squad goalkeepers, defenders, midfielders, forwards, best rated first.'],
     ['Remove', 'Deletes the player from the squad (asks first).']],
    [0.32, 0.68])

# ================================================================ 6 attributes
H1('Full player attributes')
P('Double-click a player, or press <b>Stats, skills &amp; positions…</b>, to open the attributes window. '
  'The line under the name shows the rating and the estimated game OVR, and updates as you type.')
IMG('03_attr_stats', 'Stats tab: all 25 stats, with a button to shift every field stat at once.', W * 0.85)
H2('Stats')
P('All 25 stats from Offensive Awareness to GK Reach, each 40-99. <b>Shift all field stats by</b> adds the same '
  'number to every outfield stat (or every goalkeeping stat for a goalkeeper), which is the quickest way to make a '
  'player better or worse while keeping his profile.')
IMG('04_attr_positions', 'Positions tab: A, B or C for each of the 13 positions.', W * 0.85)
H2('Positions')
P('A = natural position, B = can play there, C = not suited. The registered position is always kept at A.')
IMG('05_attr_skills', 'Skills & COM styles tab.', W * 0.85)
H2('Skills and COM playing styles')
P('Tick any of the 41 skill cards (Scissors Feint … Fighting Spirit) and the 7 COM playing styles '
  '(Trickster, Mazing Run, Speeding Bullet, Incisive Run, Long Ball Expert, Early Cross, Long Ranger).')
IMG('06_attr_style', 'Style & condition tab.', W * 0.85)
H2('Style and condition')
TBL([['Setting', 'Range', 'Notes'],
     ['Playing style', '22 styles', 'Goal Poacher, Box-to-Box, Defensive Goalkeeper … "Suggest for position" picks a sensible one.'],
     ['Form', '1-8', 'How steady the player\'s form is.'],
     ['Injury resistance', '1-3', 'Higher is tougher.'],
     ['Weak foot usage / accuracy', '1-4', 'How often and how well the weaker foot is used.'],
     ['Reputation', '1-8', 'Fame level.']],
    [0.3, 0.15, 0.55])
P('Press <b>Apply</b> to store everything in the team, then save the team.')

# ================================================================ 7 ratings
H1('Ratings')
IMG('08_ratings', 'Ratings tab with Gor Mahia\'s targets loaded from the batch settings.')
H2('How a rating is measured')
P('The game does not store an overall rating; it calculates one. TED Studio uses its own, transparent measure: the '
  'average of the stats that matter for the player\'s position.')
TBL([['Position', 'Stats averaged'],
     ['GK', 'GK Awareness, Catching, Reach, Clearing, Reflexes'],
     ['CB', 'Defensive Awareness, Ball Winning, Heading, Jump, Physical Contact, Aggression, Speed, Low Pass'],
     ['LB, RB', 'Defensive Awareness, Ball Winning, Speed, Acceleration, Stamina, Low Pass, Lofted Pass, Ball Control'],
     ['DMF, CMF', 'Low Pass, Lofted Pass, Ball Control, Tight Possession, Ball Winning, Defensive Awareness, Stamina, Offensive Awareness'],
     ['LMF, RMF, AMF, LWF, RWF', 'Ball Control, Dribbling, Tight Possession, Low Pass, Speed, Acceleration, Offensive Awareness, Finishing, Curl'],
     ['SS, CF', 'Offensive Awareness, Finishing, Ball Control, Dribbling, Speed, Acceleration, Kicking Power, Heading, Physical Contact']],
    [0.26, 0.74])
P('<b>Team OVR</b> is the average rating of the whole squad, all positions together. The Est. OVR column is a '
  'separate guess at the number the game will display.')
H2('Setting targets')
N(['Enter the averages you want for <b>GK</b>, <b>DEF</b>, <b>MID</b> and <b>FWD</b>. Leave a box empty to keep that group as it is.',
   'Optionally enter a <b>Team OVR</b>. After the group targets are applied, everyone is shifted by the same amount '
   'so that the squad average lands on it.',
   'Enter a <b>Max rating</b> (league cap). Nobody except the fixed players goes above it.',
   'Choose how players are spread: <i>keep each player\'s current gap to his group average</i> (the best player stays '
   'the best) or <i>a fresh, even spread</i> of ±4 around the target.',
   'List <b>fixed ratings</b>, one per line, as NAME = rating (for example ALPHA CHRIS ONYANGO = 75). Fixed players '
   'get exactly that rating and are not capped.',
   'Press <b>Apply targets</b>. The note under the button shows the new averages. Save the team to keep them.'])
P('<b>Load targets from batch config</b> fills the boxes with the values for this team from teams_config.json.')
BOX('Why the result can be a few tenths off.', 'Stats are whole numbers and capped at 40-99, so averages land '
    'within about ±0.4 of the target. That is expected.')

# ================================================================ 8 lineup
H1('Lineup preview')
IMG('07_lineup', 'Lineup preview: the starting XI on the club\'s own formation.')
P('The pitch shows the starting eleven placed on the team\'s preset formation, using the real positions stored in the '
  'file, attacking to the right. Each disc shows the shirt number, shirt name, formation role and rating. '
  'The panel on the right lists the formation, the XI\'s average, captain, free-kick and corner takers, penalty '
  'taker and the number of substitutes and reserves.')
H2('Auto-pick')
P('With <b>Auto-pick XI, captain &amp; set-piece takers when saving</b> ticked (the default), TED Studio chooses '
  'them every time you save:')
B(['For each formation slot, the best-rated free player who plays exactly that position; if none, the best in the '
   'same group (defence, midfield, attack); otherwise the best remaining player.',
   'Captain: the best-rated outfield player in the XI.',
   'Free kicks and corners: the two best-rated midfielders or forwards in the XI.',
   'Penalties: the best-rated forward in the XI.'])
P('Untick it to keep the lineup and takers stored in the file, or the ones you set on the Team &amp; set pieces tab. '
  'If players were removed, any reference to a missing player is tidied up on save.')

# ================================================================ 9 team
H1('Team & set pieces')
IMG('09_team', 'Club details and set-piece takers.')
B(['<b>Stadium name</b> and <b>Coach name</b>: type and press Apply. Names are stored in capitals.',
   '<b>Captain and set-piece takers</b>: captain, penalties, long and short free kicks, second free kick, left and '
   'right corners. Your choices are kept only when Auto-pick (Lineup preview tab) is off; TED Studio reminds you if it is on.'])

# ================================================================ 10 faces
H1('Faces')
P('Every player carries a face block: face shape, hair, facial hair, body measurements and skin tone. When a new '
  'player is created by copying a team-mate, he also copies that team-mate\'s face, so several players can look like '
  'twins in the game. In the 2026/27 files built before this feature, about four in five players shared a face.')
IMG('10_faces_before', 'Faces tab before: the summary counts own, shared and generic faces.')
H2('Giving players their own faces')
N(['Open the team and go to the <b>Faces</b> tab.',
   'Optionally pick an <b>extra donor folder</b> containing other .ted files. The reference season (2021-2022) is '
   'always used; it has over 400 distinct real faces of KPL players.',
   'Keep <b>Don\'t reuse faces already used by other teams in the season folder</b> ticked so no two players in the '
   'league share a face.',
   'Press <b>Give faces to players without their own</b> (only shared and generic faces change) or '
   '<b>New faces for the whole squad</b>.',
   'Check the Face column on the Squad tab, then save.'])
IMG('11_faces_after', 'After: every player has his own face.')
P('A player whose name matches a donor gets exactly that donor\'s face, so returning players keep their look. '
  'If donors ever run out, a face is reused with small changes to the body shape (never the skin or the face itself).')
BOX('Whole season at once.', 'Tick <b>Give new players their own faces</b> in Batch build to do this for every team '
    'in one go. In testing, all 608 players of the 2026/27 season ended up with distinct faces.')

# ================================================================ badge + nationality
H1('Team badge and nationalities')
H2('Team badge')
P('The club badge shows next to the team name at the top of the window and, larger, on the <b>Team &amp; set pieces</b> '
  'tab. The .ted stores the file name of its emblem PNG, which sits in the team folder. Many 2026/27 files still '
  'name their 2021 club\'s emblem (for example Mara Sugar names "Nzoia Sugar .png"); then TED Studio shows the '
  'likeliest logo PNG in the folder and says so.')
IMG('21_badge', 'Team &amp; set pieces tab with the badge panel on the right.')
B(['<b>Use this file</b> points the .ted at the logo that is shown.',
   '<b>Change badge…</b> picks any PNG (or a DDS, FTEX, JPG, BMP or TGA, which is turned into a PNG); it is copied into the team folder as "&lt;Team folder&gt;.png" and named in the .ted.',
   'Save to write the change. The Validation tab warns when the named badge file is missing.'])
H2('Nationalities from a roster file')
P('Roster files may carry a <b>Nationality</b> (or Country) column. ISO codes such as KEN, GHA, COD, COG and CIV, FIFA '
  'codes such as RSA, ZIM and TAN, and country names all work. The Import roster preview shows each player\'s country.')
IMG('22_nat_import', 'Import roster with "Only update nationalities" ticked.', W * 0.7)
B(['<b>Only update nationalities</b> (Import roster dialog) keeps the squad as it is and only sets countries, matching '
   'players by name. The status bar says how many changed and lists anyone not found in the file.',
   '<b>Tools → Update nationalities for the whole season…</b> does all teams in the season folder at once, saving each '
   'changed file (a .bak copy is made the first time). The open team is updated in memory; save it yourself.'])

# ================================================================ kits
H1('Kits and 3D preview')
P('A team file has up to <b>5 kit slots</b>: home, away, third and goalkeeper kits. Each slot names a <b>PNG kit '
  'texture</b> that sits in the same folder as the .ted (PES 2021 kit layout, 1024 or 2048 pixels square), plus the '
  'shirt, shorts and sock colours the game uses for menus and kit-clash checks, and a collar model. The <b>Kits</b> '
  'tab shows them and draws the selected kit on a 3D player.')
IMG('17_kits', 'Kits tab: the slot list on the left, the 3D preview on the right.')
H2('Importing a team\'s kits')
N(['Open the team and go to the <b>Kits</b> tab. The team must have been saved as a .ted at least once.',
   'Press <b>Import team kits…</b> and select all the PNGs of that team at once.',
   'TED Studio files each picture by its name: <b>p1</b> or <b>home</b> goes to the home slot, <b>p2</b> or '
   '<b>away</b> to the away slot, <b>p3</b> or <b>third</b> to the third kit, <b>g1</b> or <b>gk</b> to the '
   'goalkeeper slot. A name it cannot read fills the next free player slot. A slot that does not exist yet is '
   'created.',
   'Each PNG is copied into the team folder as "&lt;Team&gt; p1.png" (for example "Gor Mahia p1.png"), the slot is '
   'pointed at it, and the shirt, shorts and sock colours are read from the picture.',
   'Check the 3D preview, then <b>Save</b> to write the .ted.'])
P('Import team kits and Import PNG also accept <b>DDS and FTEX</b> textures (and JPG, BMP, TGA): TED Studio turns them '
  'into a PNG in the team folder, because the .ted names a PNG. <b>To FTEX / DDS…</b> (under the preview) opens the '
  'texture converter with the selected kit, for when you need the game-ready texture.')
P('To change a single kit, select it and press <b>Import PNG…</b>. <b>Colours from PNG</b> reads the colours again; '
  'click a colour swatch to choose one yourself (the game keeps 64 shades per channel, so a colour can shift very '
  'slightly). <b>Collar</b> picks the collar model (1-16). <b>Add slot</b> creates a new player or goalkeeper kit '
  '(it copies the name and number settings of an existing kit); <b>Remove</b> empties a slot but leaves the PNG on disk.')
IMG('18_kits_gk', 'Goalkeeper kit: goalkeeper slots get long goalkeeper sleeves in the preview.')
H2('Using the 3D preview')
B(['<b>Drag</b> with the left mouse button to turn the player; drag up or down to look from above or below.',
   '<b>Mouse wheel</b> zooms. <b>Front</b>, <b>Back</b>, <b>Side</b> and <b>¾</b> jump to a view; <b>Spin</b> turns the '
   'player once around.',
   'The sleeve list shows <b>Short sleeves</b>, <b>Long sleeves</b> or <b>Goalkeeper</b> sleeves (Auto picks goalkeeper '
   'sleeves for goalkeeper kits). <b>Tight</b> shows the tight-fit model.',
   '<b>2D</b> shows the flat texture. <b>Save image…</b> saves the current view as a PNG.',
   'A kit without a PNG is drawn plainly in its slot colours.'])
IMG('19_kits_back', 'Back view of an away kit: the back of the shirt is stored upside down in the texture; the model takes care of it.')
IMG('20_kits_2d', 'The 2D view shows the PNG texture itself.', W * 0.85)
H2('Where the 3D model comes from')
P('The 3D player model (pes_kit.glb, the same one Okarin Kit Editor uses) is <b>not included</b> in TED Studio, '
  'because its original author\'s terms are not known. The first time you open the Kits tab, TED Studio looks for '
  '<b>Okarin-Kit-Editor-*.zip</b> (or an Okarin Kit Editor folder) next to the TedStudio folder, in Downloads and on '
  'the Desktop, and copies the model into <b>TedStudio\\models</b>. Your KPL Squads folder already has the zip, so '
  'this happens on its own. Otherwise press <b>3D model…</b> and pick the zip or any .glb that uses the PES 2021 kit layout.')
BOX('Speed.', 'The Rust module draws a frame in about 30 ms, so dragging is smooth. Without it TED Studio uses a '
    'simpler flat-shaded preview drawn by Python.')
BOX('Missing PNGs.', 'Most 2026/27 clubs still name their 2021 kit files (for example Mara Sugar points at '
    '"Nzoia Sugar p1.png"), and those PNGs are not in the new team folders. The Validation tab now lists every kit '
    'whose PNG is missing; import the new kits to clear the warnings.', 'warn')

# ================================================================ texture converter
H1('Texture converter')
P('PES 2021 reads kits, badges and other pictures as <b>FTEX</b> textures (inside the game\'s data packs) and many '
  'tools work with <b>DDS</b>. The texture converter turns PNG, JPG, TGA and BMP pictures into DDS or FTEX, and DDS '
  'or FTEX back into PNG. Open it with <b>Textures…</b> in the top bar, <b>Tools → Texture converter</b>, or '
  '<b>To FTEX / DDS…</b> on the Kits tab.')
IMG('24_converter', 'The texture converter with four files waiting: two PNGs, an FTEX and a DDS.')
H2('Converting files')
N(['Press <b>Add files…</b> (or <b>Add folder…</b> for every PNG, DDS and FTEX in a folder). Each file shows the '
   'conversion it will get, its size and format.',
   'Click a file to preview it on a checkerboard, which shows transparent parts.',
   'Check the settings on the right (below). <i>Auto</i> turns pictures and DDS into FTEX, and FTEX into PNG.',
   'Leave <b>Output folder</b> empty to write each new file next to its original, or pick a folder.',
   'Press <b>Convert</b>. Files are converted side by side; the Status column and the bar show progress. '
   '<b>Log</b> shows the details and <b>Open output folder</b> opens the result.'])
IMG('25_converter_done', 'After converting: every row says Done.')
H2('Settings')
TBL([['Setting', 'What it does'],
     ['Operation', 'Auto, or one fixed conversion: PNG → FTEX, PNG/JPG/TGA → DDS, DDS → PNG, DDS → FTEX, FTEX → DDS, FTEX → PNG.'],
     ['DDS format', '<b>DXT5 / BC3</b> keeps transparency and suits kits and badges (the default). <b>DXT1 / BC1</b> is half '
                    'the size without transparency; <b>BC1a</b> has on/off transparency. Also DXT3, BC4, BC5 and uncompressed '
                    'RGBA, and normal-map variants (BC3n, BC1n) for _nrm textures.'],
     ['FTEX type', 'Diffuse for kits, badges and most pictures; Normal for normal maps (Auto picks Normal for names '
                   'ending in _nrm, _normal or _n); Material and Cube for special textures.'],
     ['Alpha', '<b>Keep as is</b>, <b>Make opaque</b>, or <b>Use PNG mask</b>: the transparency (or brightness) of the '
               'mask picture becomes the transparency of every converted file.'],
     ['Generate mipmaps', 'Adds the smaller copies the game shows at a distance. Leave it on.'],
     ['Fast compression', 'Quicker, with a slightly lower quality.'],
     ['Also save the DDS', 'Keeps the DDS made on the way to an FTEX.']],
    [0.24, 0.76])
BOX('Engines.', 'With the Rust module a 2048-pixel kit becomes an FTEX in about half a second. Without it the '
    'converter still works in pure Python, only slower, and cannot read JPG or BC7 textures. The bottom of the '
    'settings column says which engine is in use.')
BOX('Credit.', 'The converter\'s options follow PES Texture Converter 2.0.1 by Maker Dreamer, and the FTEX layout '
    'follows FtexTool by Atvaark. TED Studio has its own code; neither program is included.')

# ================================================================ languages and colours
H1('Languages and dark mode')
P('Every screen, message and tooltip is available in <b>English, Español, Français and Português</b>. Pick the '
  'language with the <b>EN</b> button at the top. Country names, skills, playing styles and stats are translated too. '
  'Player names, team names and position codes (GK, CB, CMF…) stay as they are in the game.')
IMG('27_spanish', 'TED Studio in Spanish.')
P('The <font name="Sym">☾</font> button switches to dark colours and <font name="Sym">☀</font> back to light. Changing the language or the colours '
  'redraws the window straight away; the open team, with any unsaved changes, stays open. TED Studio remembers both '
  'choices.')
IMG('26_dark', 'Dark mode.')

# ================================================================ 11 validation
H1('Validation')
IMG('12_validation', 'Validation tab: one warning, about a badge file that is not in the team folder.')
P('The checks run whenever a team loads or changes, and again before every save. The Checks chip in the header '
  'shows the result. Press <b>Run checks</b> to re-scan the season folder for ID clashes.')
TBL([['Check', 'Level'],
     ['More than 40 players', 'Error'], ['Fewer than 18 players', 'Warning'],
     ['Shirt number outside 1-99', 'Error'], ['Two players with the same shirt number', 'Error'],
     ['Player ID 0, or two players with the same ID', 'Error'],
     ['Player ID also used by another team in the season folder', 'Error (when the season check is ticked)'],
     ['Fewer than 2 goalkeepers', 'Warning'], ['No defenders, midfielders or forwards', 'Warning'],
     ['Player without a name', 'Error'], ['Player without a shirt name', 'Warning'],
     ['A kit names a PNG that is not in the team folder', 'Warning']],
    [0.7, 0.3])

# ================================================================ 12 import
H1('Importing a roster')
P('<b>Import roster…</b> replaces the open team\'s squad with players from a file or pasted text. The club itself '
  '(name, team ID, kits, emblem, stadium, coach, tactics) stays as it is.')
IMG('13_import', 'Import roster: choose the file, the team in it and the rating targets.', W * 0.72)
H2('Roster file format')
P('CSV (comma separated) or Excel (.xlsx). The first row holds column names; TED Studio recognises common names:')
TBL([['Column', 'Recognised headings', 'Required'],
     ['Player name', 'Player Name, Name, Player, Full Name', 'Yes'],
     ['Position', 'Position, Pos, Role', 'Recommended'],
     ['Shirt number', 'Jersey, Number, No, Shirt, Kit Number', 'Recommended'],
     ['Team', 'Team Name, Team, Club', 'No (the file name is used)'],
     ['Age, Height, Weight', 'Age; Height or Height (cm); Weight or Weight (kg)', 'No'],
     ['Nationality', 'Nationality, Nation, Country, Nat', 'No'],
     ['Stronger foot', 'Foot, Stronger Foot, Preferred Foot', 'No']],
    [0.22, 0.53, 0.25])
P('Positions can be groups (Goalkeeper(s), Defender(s), Midfielder(s), Forward(s)) or exact PES positions '
  '(GK, CB, LB, RB, DMF, CMF, LMF, RMF, AMF, LWF, RWF, SS, CF). Exact positions are used as given; for groups, '
  'TED Studio spreads players over sensible positions (for defenders: CB, CB, RB, LB, …). Nationality can be a '
  'country name or a 3-letter code (KEN, UGA, TAN …).')
H2('Steps')
N(['Open the team you want to fill (or any team to use as a template).',
   'Press <b>Import roster…</b>, choose the file (or <b>Paste text…</b>) and press <b>Load</b>.',
   'Pick the team in the file. TED Studio guesses it from the folder name.',
   'Check the GK/DEF/MID/FWD, Team OVR and Max targets (taken from the batch settings when the team is listed there).',
   'Leave <b>Also match returning players from the reference season</b> ticked to keep the IDs of players who were in the 2021 files.',
   'Press <b>Import</b>, review the squad, then save.'])
H2('Pasting a squad')
IMG('14_paste', 'Paste dialog: lines such as "10 Austin Odhiambo AMF 26", or a table copied from Excel or a web page.', W * 0.68)
P('Paste either a table with a header row (copied from Excel, Google Sheets, Wikipedia, Transfermarkt or a club '
  'website), or one player per line in the form <font name="Mono">number name position age</font>, where only the name '
  'is required. The dialog opens with whatever is on the clipboard. The same dialog is under <b>Tools → Paste a squad</b>.')
H2('How player IDs are chosen')
N(['A player whose first and last names match exactly one player in the current squad or the reference season keeps that player\'s ID and full record (stats, face, details).',
   'Other players reuse IDs freed by players who left this squad.',
   'When none are left, new IDs are created that no other team in the season uses (from 2147483659, i.e. 0x8000000B, upwards).'])
P('If the roster has more than 40 players it is trimmed: players are removed only from groups that have more than '
  '3 goalkeepers or 5 outfield players, starting with those without a shirt number, then the highest numbers. '
  'Duplicate names are dropped. Missing or duplicate shirt numbers get the lowest free number.')

# ================================================================ 13 batch
H1('Batch build a season')
P('<b>Batch build season…</b> rebuilds every team of a season in one run, the same way the 2026/27 KPL files were '
  'made. With the faces option off, it reproduces the current 2026/27 files byte for byte.')
IMG('16_batch_log', 'Batch build window with the 18 KPL clubs and the build log.')
H2('Settings')
TBL([['Setting', 'Meaning'],
     ['Reference season', 'The previous season\'s folder (Kenyan Premier League 2021-2022). Supplies kits, emblems, '
                          'tactics, player records, faces and IDs.'],
     ['Output season folder', 'Where the new files go, one sub-folder per team (Kenyan Premier League 2026-2027).'],
     ['Roster file', 'CSV or Excel with every player of the new season and a Team Name column.'],
     ['File suffix', 'Added to file names: "27" gives gormahia27.ted, fkfpl27.ced.'],
     ['League max rating', 'Cap for everyone except fixed ratings (73).'],
     ['ID registry file', 'CSV written to the output folder listing every player, ID, position, shirt, rating and where the ID came from.'],
     ['Copy .ced competition files', 'Copies the reference season\'s .ced files with the new suffix (only if they do not exist yet).'],
     ['Give new players their own faces', 'Gives every newly created player a unique face from the reference season.']],
    [0.3, 0.7])
H2('The teams table')
P('One row per club. Double-click a cell to edit it; press Enter to confirm.')
TBL([['Column', 'Meaning'],
     ['Team folder', 'Folder name in the output season, and the Team Name used in the roster.'],
     ['Base club', 'The reference-season club whose file is used as the template (team ID, kits, emblem, stadium, tactics). '
                   'New clubs take over the slot of a departed club, e.g. 3K FC uses Bidco United.'],
     ['Rename to, Short', 'New full and short name for clubs that replace another; leave empty to keep the base club\'s names.'],
     ['GK, DEF, MID, FWD', 'Average rating targets for each group.'],
     ['OVR', 'Target whole-squad average.']],
    [0.25, 0.75])
P('<b>Add team</b> and <b>Remove team</b> change the list. <b>Fixed ratings</b> (NAME = rating) and '
  '<b>Forced IDs</b> (NAME = player id) apply league-wide. <b>Save settings</b> writes everything to '
  'teams_config.json; <b>Build all teams</b> runs the build (it asks before replacing existing files).')
H2('What the build does, team by team')
N(['Reads the roster rows for the team, removes duplicates and trims to 40.',
   'Matches players to the reference season: forced IDs first, then team-specific forced IDs, then an exact first-and-last-name match that is unique in the whole league.',
   'Gives others IDs freed by the base club, then other freed IDs, then brand-new IDs.',
   'Builds each player from his old record (returning players) or a template record, writes names using the shirt-name rule, the position, and any real details from the settings.',
   'Sets ratings from the targets, shifts the squad to the team OVR and applies the cap and fixed ratings.',
   'Picks the XI, captain and takers, writes the file, the ID registry and the competition files.'])
H2('Shirt-name rule')
P('With <i>shirt_names</i> set to "smart" (the default): a nickname in quotes is used if present (BRIAN OCHIENG "RIO" → RIO); '
  'otherwise the last name if no team-mate shares it; otherwise a unique first name; otherwise a unique middle name; '
  'otherwise initial and last name (D.OKOTH). The national-team shirt name is always the last name.')
H2('Advanced settings in teams_config.json')
TBL([['Key', 'Example', 'Purpose'],
     ['special_players', '"ALPHA CHRIS ONYANGO": 75', 'Fixed ratings (also editable in the window).'],
     ['manual_ids', '"BYRNE OMONDI": 54990', 'Forces a player to a reference ID (hand-checked matches).'],
     ['manual_team_ids', '"MAXWELL OTIENO": ["AFC Leopards", 55442]', 'Same, but only for one club (when two players share a name).'],
     ['real_details', '"HUMPHREY MIENO": {height 181, age 37, country 67, pos CMF}', 'Real height, age, country id and position.'],
     ['shirt_names', '"smart" or "last"', 'Shirt-name rule.'],
     ['unique_faces', 'true / false', 'Same as the faces tick box.']],
    [0.22, 0.43, 0.35])
BOX('Careful.', 'Batch build overwrites the team files in the output folder and does not keep .bak copies. '
                'Edits made by hand in the Squad tab are replaced. Copy the season folder first if you want to keep them.', 'warn')

# ================================================================ 14 tools
H1('Tools menu and exports')
TBL([['Command', 'What it does'],
     ['Paste a squad into this team…', 'Opens Import roster with the paste box (section 12).'],
     ['Export team as JSON…', 'Writes the team, formation, takers and every player with all stats, positions, skills, '
                              'style and condition to a readable .json file.'],
     ['Decrypt a .ted…', 'Saves an unscrambled copy for hex editors or other tools.'],
     ['Encrypt a decrypted .ted…', 'Scrambles an unscrambled file again so the game accepts it.'],
     ['Export CSV (header button)', 'One row per player: team, slot, ID, names, position, number, rating, age, height, weight.']],
    [0.34, 0.66])

# ================================================================ 15 workflows
H1('Step-by-step workflows')
H2('A. A player joins a club mid-season')
N(['Open the club in the sidebar and press <b>Add player</b> (select a player in the same position first).',
   'Enter the full name, shirt name, number, position, age, height, nationality and rating; press Apply changes.',
   'On the Faces tab, press <b>Give faces to players without their own</b>.',
   'Check the Validation tab, then Save.'])
H2('B. A player moves between two clubs')
N(['Open the old club, select the player, <b>Export CSV</b> if you want a record, note his ID, then Remove him and save.',
   'Open the new club, Add player, enter his details and type his old ID in Player ID so the game keeps recognising him.',
   'Save. The ID check confirms the ID is used only once in the season.'])
H2('C. Rebuild the whole season from a new roster')
N(['Update the roster file (Teams\\updated roster\\kpl_full_roster_2026-27.csv) with one row per player and the Team Name column.',
   'Open Batch build season, check the folders, the targets per club and the fixed ratings.',
   'Tick <b>Give new players their own faces</b> if you want unique faces.',
   'Press Build all teams and read the log. Open a few clubs to review, then import the files into PES.'])
H2('D. Re-rate one club')
N(['Open the club, go to Ratings and press Load targets from batch config (or type new targets).',
   'Apply targets, check the chips and the Lineup preview, then Save.'])

# ================================================================ 16 troubleshooting
H1('Troubleshooting and questions')
TBL([['Problem', 'What to do'],
     ['TED Studio.exe says Python 3 was not found',
      'Install Python 3 from python.org with "Add python.exe to PATH" ticked, then try again.'],
     ['Windows protected your PC (SmartScreen)',
      'TED Studio.exe is not signed. Choose More info, then Run anyway. You can also start TedStudio.pyw instead.'],
     ['The desktop shortcut opens nothing', 'The TedStudio folder was moved. Run Create desktop shortcut.bat again.'],
     ['Status bar says "pure Python engine"',
      'The Rust module did not load (for example on 32-bit Python). Everything still works. To use it, install 64-bit Python or rebuild it with build_rust.bat.'],
     ['"Reading Excel files needs openpyxl"', 'Run <font name="Mono">pip install openpyxl</font> in a command prompt, or save the sheet as CSV.'],
     ['"Not a PES 2021 .ted file"', 'The file is from another PES version or damaged. Only 14,820-byte PES 2021 files are supported.'],
     ['Players look identical in the game', 'Use the Faces tab, or rebuild with the faces option on.'],
     ['The game shows a different overall than TED Studio', 'Expected: the game uses its own formula. Compare with the Est. OVR column.'],
     ['My captain or takers changed after saving', 'Auto-pick is on. Untick it on the Lineup preview tab.'],
     ['ID clash errors after copying teams', 'Two files in the season use the same player ID. Give one player a new ID (Add player creates unused IDs) and save.'],
     ['Kits tab says "No 3D model yet"', 'Press 3D model… and pick Okarin-Kit-Editor-0.7.4-win-x64.zip (or a PES kit .glb). The model is copied into TedStudio\\models once.'],
     ['A kit shows plain colours instead of the picture', 'The slot names a PNG that is not in the team folder. Select it and press Import PNG….'],
     ['A converted FTEX looks wrong in the game', 'Use DXT5 / BC3 with mipmaps on and FTEX type Diffuse for kits and badges. '
      'Normal maps need FTEX type Normal.'],
     ['Some text does not fit in my language', 'Widen the window or maximise it; tell us which screen so the text can be shortened.'],
     ['I want the original file back', 'Use Revert before saving, or the .bak copy made the first time the file was saved.']],
    [0.38, 0.62])

# ================================================================ version history
H1('Appendix: version history')
TBL([['Version', 'Changes'],
     ['1.6', 'Texture converter (PNG, JPG, TGA, BMP, DDS and FTEX; nine DDS formats; mipmaps, alpha options, FTEX types, '
             'batch conversion with preview and log); English, Spanish, French and Portuguese with a language button; '
             'dark mode; kits and badges from DDS or FTEX; Rust tedfast 1.2 with fast texture compression.'],
     ['1.5', 'Tooltips on buttons, tabs, checkboxes, stat chips, the badge and the kit controls.'],
     ['1.4', 'TED Studio.exe launcher and Create desktop shortcut.bat; new app icon on the window, taskbar, dialogs and '
             'the exe; Magical Kenya and Made in Kenya logos at the bottom right; status bar always visible on small screens.'],
     ['1.3', 'Nationalities from a roster file (ISO or FIFA codes or names, with a preview); "Only update nationalities"; '
             'Tools → Update nationalities for the whole season; team badge in the header and on the Team tab with Use this file '
             'and Change badge; a warning when the badge file is missing.'],
     ['1.2', 'Kits tab with 5 slots, Import team kits, colours from the PNG, Add slot and Remove; 3D kit preview with '
             'views, sleeves, tight fit, Spin, Save image and a 2D view; Rust renderer with a Python fallback; warnings for missing kit PNGs.'],
     ['1.1', 'Faces; the full attributes window; nationality, foot and skin in the player panel; estimated game OVR; '
             'Team &amp; set pieces tab; lineup from the real placements; paste a squad; Tools menu (JSON export, decrypt, encrypt).'],
     ['1.0', 'First release: season sidebar, squad editor, roster import, ratings, lineup preview, validation, batch build '
             'of a whole season, .bak copies and the Rust tedfast module.']],
    [0.12, 0.88])

# ================================================================ appendix
H1('Appendix: technical notes')
H2('File layout used (PES 2021)')
TBL([['Offset', 'Contents'],
     ['0-47', 'Header (game and data-pack versions).'], ['48-79', 'SHA-256 of the body, used to scramble it.'],
     ['80', 'Team: ID, colours, names, stadium, emblem, kits.'], ['668', 'Coach.'],
     ['756', 'Player assignment: 40 player IDs and shirt numbers.'],
     ['1040', 'Tactics: three formation presets, instructions, player order, takers, captain.'],
     ['1668', 'Kits: 5 slots of 132 bytes. Kit ID = team ID × 16384 + kit number (+128 for goalkeeper kits); PNG file name at +98; 6-bit shirt, shorts and sock colours; collar.'], ['2328', '40 player records of 312 bytes each (stats, skills, face block at +252).']],
    [0.2, 0.8])
H2('Rebuilding TED Studio.exe')
P('Install Rust as below and double-click <b>build_launcher.bat</b>. It builds rust\\launcher and copies the result '
  'over TED Studio.exe. On Windows the icon is added with the windres tool from the MinGW toolchain if present.')
H2('Rebuilding the Rust module')
N(['Install Rust from rustup.rs (and the Visual Studio C++ build tools it asks for).',
   'Double-click <b>build_rust.bat</b>. It builds rust\\tedfast and copies the result to tedstudio\\native\\tedfast.pyd.',
   'Restart TED Studio and check the status bar.'])
H2('FTEX textures')
P('An FTEX file starts with a 64-byte header (magic FTEX, version 2.03, pixel format, width, height, mipmap count, '
  'texture type), then 16 bytes per mipmap level. Each level is split into chunks of up to 16 KB that are '
  'zlib-compressed. TED Studio writes every level into the .ftex itself (no separate .ftexs files) and reads files '
  'that use .ftexs too.')
H2('Credits')
P('The extra player fields, the game-OVR estimate and the face-checking approach follow the open TEditor layout as '
  'shipped in TED Tool v1.0. The kit preview follows the PES 2021 kit texture layout and model part names used by '
  'Okarin Kit Editor 0.7.4 (GPL-3.0); no code or model from it is included. The texture converter follows the options '
  'of PES Texture Converter 2.0.1 (Maker Dreamer) and the FTEX format as documented by FtexTool (Atvaark, MIT); it uses '
  'the Rust crates texpresso, bcdec_rs and image. TED Studio is an unofficial tool and is not affiliated with Konami.')

os.makedirs(os.path.dirname(OUT), exist_ok=True)
doc = Doc(OUT)
doc.multiBuild(story)
print('written', OUT)
