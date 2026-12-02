from __future__ import annotations
__lazy_modules__ = [
    "ast", "platform", "re", "bisect",
    "pyplt",
    "ndspy.lz10", "ndspy.codeCompression", "ndspy.code"
]
import sys
if getattr(sys, 'frozen', False): # Running as a compiled .exe
    import pyi_splash # type: ignore
    pyi_splash.update_text("Importing libraries...")
import os, platform, re, math, enum
import ast
import argparse
import bisect
#import logging, time, random
from PyQt6 import QtGui, QtWidgets, QtCore#, QtMultimedia Qt6, Qt6.qsci
import ndspy
#import ndspy.graphics2D
#import ndspy.model
import ndspy.lz10
import ndspy.rom, ndspy.codeCompression, ndspy.code, ndspy.fnt
import ndspy.soundArchive
import lib
try:
    import matplotlib.pyplot as pyplt#, matplotlib.backends.backend_qtagg as qtagg
except ImportError:
    pass
if getattr(sys, 'frozen', False): # Running as a compiled .exe
    pyi_splash.update_text("Initializing Objects...")
isVXSupported = bool("lib.actimagine.package.actimagine" in sys.modules)
from lib.common import PATH_ROOT
from lib.gamedat import MUGSHOT_WIDTH_TILES, MUGSHOT_HEIGHT_TILES
REGEX_PARTITION = r".*(_\d+)$"
REGEX_FAT = r'[^\\/\?"<>\*|:;]+'
VALIDATOR_FAT = QtGui.QRegularExpressionValidator(QtCore.QRegularExpression(REGEX_FAT))
MAX_1616 = 65535.9999847412109375 # ffff.ffff

parser = argparse.ArgumentParser()
parser_group = parser.add_mutually_exclusive_group()
parser_group.add_argument("openPath", nargs='?', help="NDS ROM to open using the editor.", default=argparse.SUPPRESS)
parser_group.add_argument("-R", "--ROM", help="NDS ROM to open using the editor.", dest="openPath")
args = parser.parse_args()
"""
class ThreadSignals(QtCore.QObject): # signals can omly be emmited by QObject
    valueChanged = QtCore.pyqtSignal(int)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

class RunnableDisplayProgress(QtCore.QRunnable):

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.signals = ThreadSignals()

    def run(self):
        print("runnable active")
        value = 0
        while value < 100:
            self.signals.valueChanged.emit(value)
            time.sleep(0.5)
            value += 10
        QtCore.QMetaObject.invokeMethod(w.progress, "close", QtCore.Qt.ConnectionType.QueuedConnection)
        QtCore.QMetaObject.invokeMethod(w.progress, "setValue", QtCore.Qt.ConnectionType.QueuedConnection, QtCore.Q_ARG(int, 0))
        print("runnable finish")
"""
class FileInfo:
    def __init__(self, data: bytes | bytearray, name: str, objects: list[object]):
        """
        data `bytes|bytearray`: binary file data\n
        name `str`: name of the file\n
        objects `list[object]`: object hierarchy going from rom.files at index 0 to the most specific object
        """
        self.data = data
        self.name = name
        self.objects = objects

class MainWindow(QtWidgets.QMainWindow):
    def __init__(self):
        super().__init__()
        # expected module versions
        self.VERSION_EDITOR = "0.4.6" # objective, feature, WIP
        self.VERSION_PYTHON = "3.15.1"
        self.VERSION_PYQT = "6.12.0"
        self.VERSION_NDSPY = "4.2.0"
        self.window_width = 1024
        self.window_height = 720
        self.setWindowIcon(QtGui.QIcon(PATH_ROOT + 'icons/appicon'))
        self.setWindowTitle("Mega Man ZX Editor")
        self.temp_path = PATH_ROOT + "temp/"
        self.rom = None #ndspy.rom.NintendoDSRom # placeholder definitions
        self.isGameSupported = False
        self.gamedat = None # game-specific data from gamedat.py
        self.rom_fat = [] # list of file addresses (see loadFat())
        self.sdats: list[ndspy.soundArchive.SDAT] = [] #ndspy.soundArchive.SDAT
        self.base_address = 0 # file address in ROM
        self.relative_address = 0
        self.romToEdit_name = ''
        self.romToEdit_ext = ''
        self.romToEdit_path = '' # for overwrite save
        self.fileToEdit_name = ''
        self.fileDisplayState = "None" # States: None, Binary, Dialogue, Graphics, Font, OAM, Sound, VX, Model
        self.widget_set = "Empty" # Empty, Text, Graphics, Font, OAM, Sound, VX, Model
        self.GFX_PALETTES = [
            [0xff000000+((0x0b7421*i)%0x1000000) for i in range(256)], # default
            [
                0xff000000, 0xffffffff,
                0xff000000, 0xffff7b7b,
                0xff000000, 0xff7b7bff,
                0xff000000, 0xff7bff7b,
                0xff000000, 0xff7b7b7b
            ]*25 + [0xff000000, 0xffffffff]*3, # font
            [
                0xff639c6b, 0xff426b9c, 0xff42a5c6, 0xff84c6e7, 0xffbdefff, 0xffdeffef, 0xffb58cff, 0xffefc6ff, # generic
                0xffffdeff, 0xfff70010, 0xfff76310, 0xfff79410, 0xfff7c600, 0xfff7f710, 0xfff7f794, 0xffffffff,
                0xff7b8463, 0xff102163, 0xff395294, 0xff949cc6, 0xffd6def7, 0xffffffff, 0xff9c0029, 0xfff7394a, # ZX
                0xffff9484, 0xff108c73, 0xffffce18, 0xffffff8c, 0xffffd6bd, 0xffd68410, 0xff8c4a00, 0xff39e7c6,
                0xff000000, 0xffc6f7ff, 0xffbdd6ff, 0xffa5adf7, 0xff8c7be7, 0xff7352de, 0xff5a29ce, 0xff4200c6, # PX shield
                0xff6b10ce, 0xff8c21de, 0xffb531ef, 0xffde4aff, 0xfff763ff, 0xffff9cff, 0xffffd6ff, 0xffffffff,
                0xff000000, 0xffc6f7ff, 0xffbdd6ff, 0xffa5adf7, 0xff8c7be7, 0xff7352de, 0xff5a29ce, 0xff4200c6, # PX shield
                0xff6b10ce, 0xff8c21de, 0xffb531ef, 0xffde4aff, 0xfff763ff, 0xffff9cff, 0xffffd6ff, 0xffffffff
            ]*4, # sprites
            [0xff000000+((0x010101*i)%0x1000000) for i in range(256)], # 8bpp
            [0xff000000+((0x010101*i)%0x1000000) if i not in [0,255] else 0xffff00dd if i != 255 else 0xff000000 for i in range(256)], # cutscene
        ]
        self.gfx_palette = self.GFX_PALETTES[0]
        self.fileEdited_object = None
        self.levelEdited_ovlTable = {"entity prel": [], "entity slot": [], "entity coord": [], "level": []}
        self.levelEdited_ovl_object = None
        self.levelEdited_object = None
        self.resize(self.window_width, self.window_height)
        # Default Preferences
        self.theme_index = 0
        self.displayBase = 16
        self.displayBase_old = 16
        self.displayAlphanumeric = True
        self.firstLaunch = True
        self.noOAMItemCache = False
        self.noLevelItemCache = False
        if getattr(sys, 'frozen', False): # Running as a compiled .exe
            pyi_splash.update_text("Loading Preferences...")
        self.load_preferences()
        if getattr(sys, 'frozen', False): # Running as a compiled .exe
            pyi_splash.update_text("Loading UI...")
        self.UiComponents()

    def _post_init(self): # called when window is ready to be presented (after WidgetSets has been defined)
        self.file_editor_show(WidgetSets.EMPTY) # must be done before show to not deform the window from overload of widgets
        if getattr(sys, 'frozen', False): # Running as a compiled .exe
            pyi_splash.close()
        self.show()
        if args.openPath != None:
            self.loadROM(args.openPath)

    def load_preferences(self):
        lib.ini_rw.read(self, "SETTINGS", property_type="int", exc=["displayAlphanumeric"])
        lib.ini_rw.read(self, "SETTINGS", property_type="bool", inc=["displayAlphanumeric"])
        lib.ini_rw.read(self, "PERFORMANCE", property_type="bool")
        lib.ini_rw.read(self, "MISC", property_type="bool")
        if self.firstLaunch:
            firstLaunch_dialog = QtWidgets.QMessageBox()
            firstLaunch_dialog.setWindowTitle("Mega Man ZX Editor - First Launch")
            firstLaunch_dialog.setWindowIcon(QtGui.QIcon(PATH_ROOT + 'icons/information'))
            firstLaunch_dialog.setTextFormat(QtCore.Qt.TextFormat.MarkdownText)
            firstLaunch_dialog.setText(f"""Thank you for trying out Mega Man ZX Editor!
                                       \rThe current version is {self.VERSION_EDITOR}."""
                                       )
            firstLaunch_dialog.setInformativeText(f"""Editor's current features ({self.VERSION_EDITOR.split('.')[1]}):
                                                  \r- Dialogue text editor
                                                  \r- Patcher(not many patches available yet)
                                                  \r- Graphics editor
                                                  \r- Font editor

                                                  \rWIP ({self.VERSION_EDITOR.split('.')[2]}):
                                                  \r- Sound data editor
                                                  \r- VX file editor
                                                  \r- OAM editor
                                                  \r- Level editor
                                                  \r- Dialogue name editor
                                                  \r- 3D Model editor""")
            #firstLaunch_dialog.setDetailedText("abc")
            firstLaunch_dialog.exec()

    def widgetIcon_update(self, widget: QtWidgets.QWidget, checkedicon: QtGui.QImage, uncheckedicon: QtGui.QImage):
        if widget.isChecked():
            widget.setIcon(checkedicon)
        else:
            widget.setIcon(uncheckedicon)

    def UiComponents(self):
        # reusable
        self.window_progress = QtWidgets.QMdiSubWindow()
        self.window_progress.setWindowFlags(QtCore.Qt.WindowType.Window | QtCore.Qt.WindowType.CustomizeWindowHint | QtCore.Qt.WindowType.WindowStaysOnTopHint | QtCore.Qt.WindowType.FramelessWindowHint)
        self.window_progress.resize(250, 35)
        self.window_progress.setWindowTitle("Progress")
        #self.window_progress.layout().addWidget(self.label_progress)

        self.progress = QtWidgets.QProgressBar(self.window_progress)

        self.layout_progress_title = QtWidgets.QHBoxLayout()

        self.label_progress_title = QtWidgets.QLabel(self.window_progress)
        self.label_progress_icon = QtWidgets.QLabel(self.window_progress)
        self.label_progress = QtWidgets.QLabel(self.window_progress)

        self.layout_progress_title.addWidget(self.label_progress_icon)
        self.layout_progress_title.addWidget(self.label_progress_title)

        self.window_progress.layout().addItem(self.layout_progress_title)
        self.window_progress.layout().addWidget(self.progress)
        self.window_progress.layout().addWidget(self.label_progress)
        # Menus
        self.openAction = QtGui.QAction(QtGui.QIcon(PATH_ROOT + 'icons/folder-horizontal-open'), '&Open', self)    
        self.openAction.setShortcut('Ctrl+O')
        self.openAction.setStatusTip('Open ROM')
        self.openAction.triggered.connect(self.openCall)

        self.saveAction = QtGui.QAction(QtGui.QIcon(PATH_ROOT + 'icons/disk'), '&Save', self)    
        self.saveAction.setShortcut('Ctrl+S')
        self.saveAction.setStatusTip('Save ROM')
        self.saveAction.triggered.connect(self.saveCall)
        self.saveAction.setDisabled(True)

        self.exportAction = QtGui.QAction(QtGui.QIcon(PATH_ROOT + 'icons/blueprint--arrow'), '&Export...', self)        
        self.exportAction.setShortcut('Ctrl+E')
        self.exportAction.setStatusTip('Export file in binary or converted format')
        self.exportAction.triggered.connect(lambda: self.exportCall(self.tree.currentItem()))
        self.exportAction.setDisabled(True)

        self.replaceAction = QtGui.QAction(QtGui.QIcon(PATH_ROOT + 'icons/blue-document-import'), '&Replace...', self)
        self.replaceAction.setShortcut('Ctrl+R')
        self.replaceAction.setStatusTip('Replace with file in binary or converted format')
        self.replaceAction.triggered.connect(lambda: self.replaceCall(self.tree.currentItem()))
        self.replaceAction.setDisabled(True)

        self.replacebynameAction = QtGui.QAction(QtGui.QIcon(PATH_ROOT + 'icons/blue-document-import'), '&Replace by name...', self)        
        self.replacebynameAction.setStatusTip('Replace with file of same name in binary or converted format')
        self.replacebynameAction.triggered.connect(self.replacebynameCall)

        self.insertfAction = QtGui.QAction(QtGui.QIcon(PATH_ROOT + 'icons/blue-document-import'), '&Insert...', self)        
        self.insertfAction.setStatusTip('Add file to filesystem in binary or converted format')
        self.insertfAction.triggered.connect(self.insertCall)

        self.menu_bar = self.menuBar()
        self.fileMenu = self.menu_bar.addMenu('&File')
        self.fileMenu.addActions([self.openAction, self.saveAction, self.exportAction])
        self.importSubmenu = self.fileMenu.addMenu('&Import...')
        #self.importSubmenu.setStatusTip('Use external file to replace a file in ROM')
        self.importSubmenu.setIcon(QtGui.QIcon(PATH_ROOT + 'icons/blue-document-import'))
        self.importSubmenu.addActions([self.replaceAction, self.replacebynameAction, self.insertfAction])
        self.importSubmenu.setDisabled(True)


        self.dialog_about = QtWidgets.QDialog(self)
        self.dialog_about.setWindowIcon(QtGui.QIcon(PATH_ROOT + 'icons/information'))
        self.dialog_about.setWindowTitle("About Mega Man ZX Editor")
        self.dialog_about.resize(500, 500)
        self.dialog_about.setLayout(QtWidgets.QGridLayout())
        self.dialog_about.layout().setContentsMargins(0,0,0,0)
        self.dialog_about.layout().setSpacing(0)
        self.text_about = QtWidgets.QTextBrowser(self.dialog_about)
        self.text_about.resize(self.dialog_about.width(), self.dialog_about.height())
        self.text_about.setText(
            f"""Supports:\
            \rMEGAMANZX (Mega Man ZX)\
            \rROCKMANZX (ロックマン ゼクス)\
            \rMEGAMANZXA (Mega Man ZX Advent)\
            \rROCKMANZXA (ロックマンゼクス アドベント)\

            \rVersionning:\
            \rEditor version: {self.VERSION_EDITOR} (final objective(s) completed, major functional features, WIP features)\
            \rPython version: {self.VERSION_PYTHON} (your version is {platform.python_version()})\
            \rPyQt version: {self.VERSION_PYQT} (your version is {QtCore.PYQT_VERSION_STR})\
            \rNDSPy version: {self.VERSION_NDSPY} (your version is {list(ndspy.VERSION)[0]}.{list(ndspy.VERSION)[1]}.{list(ndspy.VERSION)[2]})"""
        )
        self.button_aboutQt = QtWidgets.QPushButton("About Qt", self.dialog_about)
        self.button_aboutQt.pressed.connect(lambda: app.aboutQt())
        self.dialog_about.layout().addWidget(self.text_about)
        self.dialog_about.layout().addWidget(self.button_aboutQt)

        self.aboutAction = QtGui.QAction(QtGui.QIcon(PATH_ROOT + 'icons/information'), '&About', self)
        self.aboutAction.setStatusTip('Show information about the application')
        self.aboutAction.triggered.connect(lambda: self.dialog_about.exec())

        self.dialog_settings = QtWidgets.QDialog(self)
        self.dialog_settings.setWindowTitle("Settings")
        self.dialog_settings.resize(250, 50)
        self.dialog_settings.setLayout(QtWidgets.QGridLayout())
        self.tabs_settings = QtWidgets.QTabWidget(self.dialog_settings)
        self.page_settings_general = QtWidgets.QWidget(self.tabs_settings)
        self.page_settings_general.setLayout(QtWidgets.QGridLayout())
        self.page_settings_performance = QtWidgets.QWidget(self.tabs_settings)
        self.page_settings_performance.setLayout(QtWidgets.QGridLayout())
        self.tabs_settings.addTab(self.page_settings_general, "General")
        self.tabs_settings.addTab(self.page_settings_performance, "Performance")
        # General Settings
        self.label_theme = QtWidgets.QLabel("Theme", self.page_settings_general)
        self.dropdown_theme = QtWidgets.QComboBox(self.page_settings_general)
        self.dropdown_theme.addItems(QtWidgets.QStyleFactory.keys())
        self.dropdown_theme.addItem("Custom")
        self.switch_theme(True) # Update theme dropdown with current option
        self.dropdown_theme.activated.connect(lambda: self.switch_theme())
        self.label_base = QtWidgets.QLabel("Numeric Base", self.page_settings_general)
        self.field_base = QtWidgets.QSpinBox(self.page_settings_general)
        self.field_base.setValue(self.displayBase)
        self.field_base.setRange(-1000, 1000)
        self.field_base.editingFinished.connect(lambda: setattr(self, "displayBase", self.field_base.value()))
        self.field_base.editingFinished.connect(lambda: self.reloadCall())
        self.checkbox_alphanumeric = QtWidgets.QCheckBox(self.page_settings_general)
        self.checkbox_alphanumeric.setText("Alphanumeric Numbers")
        self.checkbox_alphanumeric.setChecked(self.displayAlphanumeric)
        self.checkbox_alphanumeric.toggled.connect(lambda: setattr(self, "displayAlphanumeric", not self.displayAlphanumeric))
        self.checkbox_alphanumeric.toggled.connect(lambda: self.reloadCall())
        # Performance Settings
        self.checkbox_noOAMItemCache = QtWidgets.QCheckBox(self.page_settings_performance)
        self.checkbox_noOAMItemCache.checkStateChanged.connect(lambda: setattr(self, "noOAMItemCache", self.checkbox_noOAMItemCache.isChecked()))
        self.checkbox_noOAMItemCache.setChecked(self.noOAMItemCache)
        self.checkbox_noOAMItemCache.setText("Disable OAMObjectItem coordinate cache")
        self.checkbox_noOAMItemCache.setToolTip("Sacrifices some graphical fidelity in favor of faster rendering when zooming in/out")
        self.checkbox_noOAMItemCache.setToolTipDuration(10000)
        self.checkbox_noLevelItemCache = QtWidgets.QCheckBox(self.page_settings_performance)
        self.checkbox_noLevelItemCache.checkStateChanged.connect(lambda: setattr(self, "noLevelItemCache", self.checkbox_noLevelItemCache.isChecked()))
        self.checkbox_noLevelItemCache.setChecked(self.noLevelItemCache)
        self.checkbox_noLevelItemCache.setText("Disable LevelTileItem coordinate cache")
        self.checkbox_noLevelItemCache.setToolTip("Sacrifices some graphical fidelity in favor of faster rendering when zooming in/out")
        self.checkbox_noLevelItemCache.setToolTipDuration(10000)

        self.dialog_settings.layout().addWidget(self.tabs_settings)
        self.page_settings_general.layout().addWidget(self.label_theme)
        self.page_settings_general.layout().addWidget(self.dropdown_theme)
        self.page_settings_general.layout().addWidget(self.label_base)
        self.page_settings_general.layout().addWidget(self.field_base)
        self.page_settings_general.layout().addWidget(self.checkbox_alphanumeric)
        self.page_settings_performance.layout().addWidget(self.checkbox_noOAMItemCache)
        self.page_settings_performance.layout().addWidget(self.checkbox_noLevelItemCache)

        self.settingsAction = QtGui.QAction(QtGui.QIcon(PATH_ROOT + 'icons/gear'), '&Settings', self)
        self.settingsAction.setStatusTip('Settings')
        self.settingsAction.triggered.connect(lambda: self.dialog_settings.exec())

        self.exitAction = QtGui.QAction(QtGui.QIcon(PATH_ROOT + 'icons/door'), '&Exit', self)
        self.exitAction.setStatusTip('Exit application')
        self.exitAction.triggered.connect(self.close)

        self.appMenu = self.menu_bar.addMenu('&Application')
        self.appMenu.addActions([self.aboutAction, self.settingsAction, self.exitAction])

        self.displayConvAction = QtGui.QAction(QtGui.QIcon(PATH_ROOT + 'icons/brain'), '&Converted formats', self)
        self.displayConvAction.setStatusTip('Displays files in a readable format instead of "raw" hex format.')
        self.displayConvAction.setCheckable(True)
        self.displayConvAction.setChecked(True)
        self.displayConvAction.triggered.connect(self.display_format_toggleCall)

        self.viewAdaptAction = QtGui.QAction(QtGui.QIcon(PATH_ROOT + 'icons/document-node'), '&Adapt', self)
        self.viewAdaptAction.setStatusTip('Files will be decrypted on a case per case basis.')

        self.viewDialogueAction = QtGui.QAction(QtGui.QIcon(PATH_ROOT + 'icons/document-text'), '&Dialogue', self)
        self.viewDialogueAction.setStatusTip('Files will be decrypted as in-game dialogues.')

        self.viewFontAction = QtGui.QAction(QtGui.QIcon(PATH_ROOT + 'icons/edit'), '&Font', self)
        self.viewFontAction.setStatusTip('Files will be decrypted as font graphics.')

        self.viewGraphicAction = QtGui.QAction(QtGui.QIcon(PATH_ROOT + 'icons/appicon'), '&Graphics', self)
        self.viewGraphicAction.setStatusTip('Files will be decrypted as graphics.')

        self.viewOAMAction = QtGui.QAction(QtGui.QIcon(PATH_ROOT + 'icons/block'), '&OAM', self)
        self.viewOAMAction.setStatusTip('Files will be decrypted as Object Attribute Memory data.')

        self.viewPAnmAction = QtGui.QAction(QtGui.QIcon(PATH_ROOT + 'icons/palette'), '&PAnm', self)
        self.viewPAnmAction.setStatusTip('Files will be decrypted as Palette Animation data.')

        self.viewModelAction = QtGui.QAction(QtGui.QIcon(PATH_ROOT + 'icons/cube'), '&Model', self) # ice icon
        self.viewModelAction.setStatusTip('Files will be decrypted as NDS Geometry data.')

        self.viewFormatsGroup = QtGui.QActionGroup(self) #group for mutually exclusive togglable items
        self.viewFormatsGroup.addAction(self.viewAdaptAction)
        self.viewFormatsGroup.addAction(self.viewDialogueAction)
        self.viewFormatsGroup.addAction(self.viewFontAction)
        self.viewFormatsGroup.addAction(self.viewGraphicAction)
        self.viewFormatsGroup.addAction(self.viewOAMAction)
        self.viewFormatsGroup.addAction(self.viewPAnmAction)
        self.viewFormatsGroup.addAction(self.viewModelAction)
        for action in self.viewFormatsGroup.actions():
            action.setCheckable(True)
            action.triggered.connect(lambda: self.treeCall())
        self.viewAdaptAction.setChecked(True)

        self.viewMenu = self.menu_bar.addMenu('&View')
        self.viewMenu.addAction(self.displayConvAction)
        self.displayFormatSubmenu = self.viewMenu.addMenu(QtGui.QIcon(PATH_ROOT + 'icons/document-convert'), '&Set edit mode...')
        self.displayFormatSubmenu.addAction(self.viewAdaptAction)
        self.displayFormatSubmenu.addSeparator()
        self.displayFormatSubmenu.addActions(self.viewFormatsGroup.actions()[1:])

        #Toolbar
        self.toolbar = lib.widget.Toolbar("Main Toolbar", span=[23, self.width()])
        self.toolbar.setSizePolicy(QtWidgets.QSizePolicy.Policy.Ignored, QtWidgets.QSizePolicy.Policy.Ignored)
        self.addToolBar(self.toolbar)

        self.action_open = QtGui.QAction(QtGui.QIcon(PATH_ROOT + 'icons/folder-horizontal-open'), "Load ROM from Disk", self)
        self.action_open.setStatusTip("Open NDS or SRL file to be able to edit its contents.")
        self.action_open.triggered.connect(self.openCall)
        self.action_save = QtGui.QAction(QtGui.QIcon(PATH_ROOT + 'icons/disk'), "Save ROM to Disk", self)
        self.action_save.setStatusTip("Generate ROM with saved changes; unsaved changes will remain unsaved.")
        self.action_save.triggered.connect(self.saveCall)
        self.action_save.setDisabled(True)
        self.button_playtest = lib.widget.HoldButton(QtGui.QIcon(PATH_ROOT + 'icons/control'), "", self)
        self.button_playtest.setToolTip("Playtest ROM (Hold for options)")
        self.button_playtest.setStatusTip("Create a temporary ROM to test saved changes")
        self.button_playtest.allow_repeat = False
        self.button_playtest.allow_press = True
        self.button_playtest.pressed_quick.connect(lambda: self.testCall(True))
        self.button_playtest.held.connect(lambda: self.testCall(False))
        self.button_playtest.setDisabled(True)
        self.button_reload = lib.widget.HoldButton(QtGui.QIcon(PATH_ROOT + 'icons/arrow-circle-315'), "", self)
        self.button_reload.setToolTip("Reload Interface (Hold for deep reload)")
        self.button_reload.setStatusTip("Reload the displayed data(all changes that aren't saved will be lost)")
        self.button_reload.allow_repeat = False
        self.button_reload.allow_press = True
        self.button_reload.pressed_quick.connect(lambda: self.reloadCall(1))
        self.button_reload.held.connect(lambda: self.reloadCall(2))
        self.action_sdat = QtGui.QAction(QtGui.QIcon(PATH_ROOT + 'icons/speaker-volume'), "Open Sound Data Archive", self)
        self.action_sdat.setStatusTip("Show the contents of this ROM's sdat file")
        self.action_sdat.triggered.connect(lambda: self.dialogOpenCall("dialog_sdat"))
        self.action_sdat.setDisabled(True)
        self.action_arm9 = QtGui.QAction(QtGui.QIcon(PATH_ROOT + 'icons/processor-num-9'), "Open ARM9", self)
        self.action_arm9.setStatusTip("Show the contents of this ROM's ARM9")
        self.action_arm9.triggered.connect(lambda: self.dialogOpenCall("dialog_arm9"))
        self.action_arm9.setDisabled(True)
        self.action_arm7 = QtGui.QAction(QtGui.QIcon(PATH_ROOT + 'icons/processor-num-7'), "Open ARM7", self)
        self.action_arm7.setStatusTip("Show the contents of this ROM's ARM7")
        self.action_arm7.triggered.connect(lambda: self.dialogOpenCall("dialog_arm7"))
        self.action_arm7.setDisabled(True)
        #self.button_codeedit = QtGui.QAction(QtGui.QIcon(PATH_ROOT + 'icons/document-text'), "Open code", self)
        #self.button_codeedit.setStatusTip("Edit the ROM's code")
        #self.button_codeedit.triggered.connect(self.codeeditCall)
        #self.button_codeedit.setDisabled(True)
        self.toolbar.addActions([self.action_open, self.action_save, self.action_arm9, self.action_arm7, self.action_sdat])
        self.toolbar.insertWidget(self.action_arm9, self.button_playtest)
        self.toolbar.addWidget(self.button_reload)
        self.toolbar.addSeparator()

        #Tabs
        self.tabs = QtWidgets.QTabWidget(self)
        self.setCentralWidget(self.tabs)

        self.page_explorer = QtWidgets.QWidget(self.tabs)
        self.page_explorer.setLayout(QtWidgets.QHBoxLayout())

        self.page_leveleditor = QtWidgets.QWidget(self.tabs)
        self.page_leveleditor.setLayout(QtWidgets.QHBoxLayout())
        self.page_leveleditor.layout().setSpacing(1)
        self.page_leveleditor.layout().setContentsMargins(0,0,0,0)

        self.page_tweaks = QtWidgets.QWidget(self.tabs)
        self.page_tweaks.setLayout(QtWidgets.QVBoxLayout())
        self.page_tweaks.layout().setContentsMargins(0,9,0,0)

        self.page_patches = QtWidgets.QWidget(self.tabs)
        self.page_patches.setLayout(QtWidgets.QGridLayout())

        self.tabs.addTab(self.page_explorer, "File Explorer")
        self.tabs.addTab(self.page_leveleditor, "Level Editor") # Coming Soon™
        self.tabs.addTab(self.page_tweaks, "Tweaks") # Coming Soon™
        self.tabs.addTab(self.page_patches, "Patches") # Coming Soon™
        self.tabs.currentChanged.connect(self.tabChangeCall)

        #  ROM-related
        # ARM

        self.dialog_arm9 = QtWidgets.QMainWindow(self) # "independent" window: can move anywhere on screen, but still affected by main window
        self.dialog_arm9.setWindowTitle("ARM9")
        self.dialog_arm9.setWindowIcon(QtGui.QIcon(PATH_ROOT + 'icons/processor-num-9'))
        self.dialog_arm9.resize(600, 400)

        self.tabs_arm9 = QtWidgets.QTabWidget(self.dialog_arm9)
        self.dialog_arm9.setCentralWidget(self.tabs_arm9)

        self.page_arm9 = QtWidgets.QWidget(self.tabs_arm9)
        self.page_arm9.setLayout(QtWidgets.QVBoxLayout())
        self.page_arm9Ovltable = QtWidgets.QWidget(self.tabs_arm9)
        self.page_arm9Ovltable.setLayout(QtWidgets.QHBoxLayout())

        self.dialog_arm9_dialogueNames = QtWidgets.QMainWindow(self)
        self.dialog_arm9_dialogueNames.setWindowTitle("ARM9 - Dialogue Names")
        self.dialog_arm9_dialogueNames.setWindowIcon(QtGui.QIcon(PATH_ROOT + 'icons/document-text'))

        self.page_dialoguenames = QtWidgets.QWidget(self.dialog_arm9_dialogueNames)
        self.page_dialoguenames.setLayout(QtWidgets.QGridLayout())
        self.button_dialogueNames_save = QtWidgets.QPushButton("Save Name", self.page_dialoguenames)
        self.button_dialogueNames_save.pressed.connect(self.saveDialogueName)
        self.button_dialogueNames_save.setDisabled(True)
        self.dropdown_dialogueNames = QtWidgets.QComboBox(self.page_dialoguenames)
        self.dropdown_dialogueNames.setPlaceholderText("Select name index...")
        self.dropdown_dialogueNames.currentIndexChanged.connect(self.loadDialogueName)
        self.dropdown_dialogueNames_lang = QtWidgets.QComboBox(self.page_dialoguenames)
        self.dropdown_dialogueNames_lang.addItems(["jp", "en"])
        self.dropdown_dialogueNames_lang.currentIndexChanged.connect(lambda: self.dropdown_dialogueNames.setCurrentIndex(-1))
        self.textEdit_dialogueNames = lib.widget.LongTextEdit(self.page_dialoguenames, charmap=lib.dialogue.CHARMAP_DIALOGUENAME_ZX_EN)
        self.textEdit_dialogueNames.textChanged.connect(lambda: self.button_dialogueNames_save.setDisabled(False))
        self.textEdit_dialogueNames.setMaximumHeight(30)

        self.dialog_arm9_dialogueNames.setCentralWidget(self.page_dialoguenames)
        self.page_dialoguenames.layout().addWidget(self.button_dialogueNames_save, 0,0,1,2)
        self.page_dialoguenames.layout().addWidget(self.dropdown_dialogueNames, 1,0,1,1)
        self.page_dialoguenames.layout().addWidget(self.dropdown_dialogueNames_lang, 1,1,1,1)
        self.page_dialoguenames.layout().addWidget(self.textEdit_dialogueNames, 2,0,1,2)

        self.tabs_arm9.addTab(self.page_arm9, "Main Code")
        self.tabs_arm9.addTab(self.page_arm9Ovltable, "Overlays")

        self.action_arm9_dialogueNames = QtGui.QAction(QtGui.QIcon(PATH_ROOT + 'icons/document-text'), "Dialogue Names", self.dialog_arm9)
        self.action_arm9_dialogueNames.triggered.connect(lambda: self.dialogOpenCall("dialog_arm9_dialogueNames"))
        self.toolbar_arm9 = lib.widget.Toolbar("ARM9 Toolbar")
        self.toolbar_arm9.addActions([self.action_arm9_dialogueNames])

        self.tree_arm9 = lib.widget.EditorTree(self.page_arm9)
        self.tree_arm9.ContextNameType = "code-section at "
        self.tree_arm9.setColumnCount(3)
        self.tree_arm9.setHeaderLabels(["RAM Address", "Name", "Implicit", "BSS Size"])
        self.tree_arm9.setContextMenuPolicy(QtCore.Qt.ContextMenuPolicy.CustomContextMenu)

        self.page_arm9.layout().addWidget(self.toolbar_arm9)
        self.page_arm9.layout().addWidget(self.tree_arm9)


        self.tree_arm9Ovltable = lib.widget.EditorTree(self.page_arm9Ovltable)
        self.tree_arm9Ovltable.ContextNameType = "overlay "
        self.tree_arm9Ovltable.setColumnCount(10)
        self.tree_arm9Ovltable.setHeaderLabels(["File ID", "RAM Address", "Compressed", "Size", "RAM Size", "BSS Size", "StaticInit Start", "StaticInit End", "Flags", "Verify Hash"])
        self.tree_arm9Ovltable.setContextMenuPolicy(QtCore.Qt.ContextMenuPolicy.CustomContextMenu)

        self.page_arm9Ovltable.layout().addWidget(self.tree_arm9Ovltable)


        self.dialog_arm7 = QtWidgets.QMainWindow(self)
        self.dialog_arm7.setWindowTitle("ARM7")
        self.dialog_arm7.setWindowIcon(QtGui.QIcon(PATH_ROOT + 'icons/processor-num-7'))
        self.dialog_arm7.resize(600, 400)

        self.tabs_arm7 = QtWidgets.QTabWidget(self.dialog_arm7)
        self.dialog_arm7.setCentralWidget(self.tabs_arm7)

        self.page_arm7 = QtWidgets.QWidget(self.tabs_arm7)
        self.page_arm7.setLayout(QtWidgets.QHBoxLayout())
        self.page_arm7Ovltable = QtWidgets.QWidget(self.tabs_arm7)
        self.page_arm7Ovltable.setLayout(QtWidgets.QHBoxLayout())

        self.tabs_arm7.addTab(self.page_arm7, "Main Code")
        self.tabs_arm7.addTab(self.page_arm7Ovltable, "Overlays")

        self.tree_arm7 = lib.widget.EditorTree(self.page_arm7)
        self.page_arm7.layout().addWidget(self.tree_arm7)
        self.tree_arm7.ContextNameType = "code-section at "
        self.tree_arm7.setColumnCount(3)
        self.tree_arm7.setHeaderLabels(["RAM Address", "Name", "Implicit", "BSS Size"])
        self.tree_arm7.setContextMenuPolicy(QtCore.Qt.ContextMenuPolicy.CustomContextMenu)

        self.tree_arm7Ovltable = lib.widget.EditorTree(self.page_arm7Ovltable)
        self.page_arm7Ovltable.layout().addWidget(self.tree_arm7Ovltable)
        self.tree_arm7Ovltable.ContextNameType = "overlay "
        self.tree_arm7Ovltable.setColumnCount(10)
        self.tree_arm7Ovltable.setHeaderLabels(["File ID", "RAM Address", "Compressed", "Size", "RAM Size", "BSS Size", "StaticInit Start", "StaticInit End", "Flags", "Verify Hash"])
        self.tree_arm7Ovltable.setContextMenuPolicy(QtCore.Qt.ContextMenuPolicy.CustomContextMenu)

        # File explorer
        self.tree = lib.widget.EditorTree(self.page_explorer)
        self.tree.setVerticalScrollBarPolicy(QtCore.Qt.ScrollBarPolicy.ScrollBarAlwaysOn)
        self.page_explorer.layout().setAlignment(QtCore.Qt.AlignmentFlag.AlignLeft)
        self.page_explorer.layout().addWidget(self.tree, 0)
        self.tree.setMaximumWidth(450)
        self.tree.setColumnCount(3)
        self.tree.setHeaderLabels(["File ID", "Name", "Type"])
        self.tree.setContextMenuPolicy(QtCore.Qt.ContextMenuPolicy.CustomContextMenu)
        self.tree_called = False
        self.tree.itemSelectionChanged.connect(lambda: self.treeCall(addr_reset=True))

        self.layout_editzone = QtWidgets.QVBoxLayout()
        self.page_explorer.layout().addItem(self.layout_editzone)
        self.layout_editzone_row0 = QtWidgets.QHBoxLayout()
        self.layout_editzone_row1 = QtWidgets.QHBoxLayout()
        self.layout_editzone_row2 = QtWidgets.QHBoxLayout()
        self.layout_editzone_row3 = QtWidgets.QHBoxLayout()
        self.widget_colorpick = QtWidgets.QWidget(self.page_explorer)
        self.layout_colorpick = lib.widget.GridLayout()
        self.layout_colorpick.setAlignment(QtCore.Qt.AlignmentFlag.AlignLeft)
        self.layout_colorpick.setContentsMargins(0,2,5,0)
        self.layout_colorpick.setSpacing(0)
        self.widget_colorpick.setLayout(self.layout_colorpick)

        self.button_file_save = QtWidgets.QPushButton("Save changes", self.page_explorer)
        self.button_file_save.setMaximumWidth(100)
        self.button_file_save.setToolTip("save this file's changes")
        self.button_file_save.pressed.connect(self.save_filecontent)
        self.button_file_save.setDisabled(True)
        self.button_file_save.hide()

        self.file_content = QtWidgets.QGridLayout()
        self.file_content_text = lib.widget.LongTextEdit(self.page_explorer)
        self.file_content_text.setSizePolicy(QtWidgets.QSizePolicy.Policy.Expanding, QtWidgets.QSizePolicy.Policy.Expanding)
        font = QtGui.QFont("Monospace")
        font.setStyleHint(QtGui.QFont.StyleHint.TypeWriter)
        self.file_content_text.setFont(font)
        self.file_content_text.setContextMenuPolicy(QtCore.Qt.ContextMenuPolicy.NoContextMenu)
        self.file_content_text.cursorPositionChanged.connect(lambda: self.updateDialoguePreview())
        self.file_content_text.textChanged.connect(lambda: self.button_file_save.setDisabled(False))
        self.file_content_text.setDisabled(True)

        self.dropdown_textindex = QtWidgets.QComboBox(self.page_explorer)
        self.dropdown_textindex.setSizePolicy(QtWidgets.QSizePolicy.Policy.Expanding, QtWidgets.QSizePolicy.Policy.Fixed)
        self.dropdown_textindex.previousIndex = self.dropdown_textindex.currentIndex()
        self.dropdown_textindex.currentIndexChanged.connect(lambda: self.treeCall())

        self.checkbox_textoverwite = QtWidgets.QCheckBox("Overwite\n existing text", self.page_explorer)
        self.checkbox_textoverwite.setStatusTip("With this enabled, writing text won't change filesize")
        self.checkbox_textoverwite.clicked.connect(lambda: self.file_content_text.setOverwriteMode(not self.file_content_text.overwriteMode()))

        self.checkbox_preview = QtWidgets.QCheckBox("Preview page", self.page_explorer)
        self.checkbox_preview.setStatusTip("Show how the text looks in-game")
        self.checkbox_preview.clicked.connect(lambda: self.gfx_view_dialogue.setVisible(self.checkbox_preview.isChecked()))
        self.checkbox_preview.setChecked(True)

        self.gfx_view_dialogue = lib.widget.View(self.page_explorer)
        self.gfx_view_dialogue.setMaximumHeight(150)
        self.gfx_view_dialogue.viewed_text = "" # used to determine if view should be re-drawn

        self.layout_editzone_row1.addWidget(self.checkbox_textoverwite)
        self.layout_editzone_row1.addWidget(self.checkbox_preview)
        self.layout_editzone_row1.addWidget(self.dropdown_textindex)
        self.layout_editzone_row2.addWidget(self.gfx_view_dialogue)

        self.file_content_gfx = lib.widget.GFXView(self.page_explorer)
        self.file_content_gfx.setSizePolicy(QtWidgets.QSizePolicy.Policy.Ignored, QtWidgets.QSizePolicy.Policy.Expanding)
        self.file_content.addWidget(self.file_content_gfx)
        self.file_content.addWidget(self.file_content_text)

        self.dropdown_gfx_depth = QtWidgets.QComboBox(self.page_explorer)
        self.dropdown_gfx_depth.addItems(["1bpp", "4bpp", "8bpp"])# order of names is determined by the enum in dataconverter
        self.dropdown_gfx_depth.currentIndexChanged.connect(lambda: self.treeCall())# Update gfx with current depth

        self.font_caps = QtGui.QFont()
        self.font_caps.setCapitalization(QtGui.QFont.Capitalization.AllUppercase)
        
        #Address bar
        self.field_address = lib.widget.BetterSpinBox(self.page_explorer)
        self.field_address.set_numfill(8)
        self.field_address.setFont(self.font_caps)
        self.field_address.setValue(self.base_address+self.relative_address)
        self.field_address.isInt = True
        #self.field_address.setPrefix("0x")
        #self.field_address.textChanged.connect(lambda: self.value_update_Call("relative_address", library.dataconverter.baseToInt(library.dataconverter.strToBase(self.field_address.text()), self.field_address.displayIntegerBase()) - self.base_address, True))
        self.field_address.textChanged.connect(lambda: self.value_update_Call("relative_address", int(self.field_address.valueFromText(self.field_address.text()) - self.base_address), True))
        self.field_address.setDisabled(True)
        self.field_address.hide()
        #notes
        self.label_file_size = QtWidgets.QLabel(self.page_explorer)
        self.label_file_size.setContentsMargins(5,0,0,0)
        self.label_file_size.setText("Size: N/A")
        self.label_file_size.hide()

        self.button_view_save = QtWidgets.QPushButton(QtGui.QIcon(PATH_ROOT + 'icons/blueprint--arrow'), "", self.page_explorer)
        self.button_view_save.setMaximumWidth(25)
        self.button_view_save.setToolTip("Save to bmp")
        self.button_view_save.setStatusTip("Generate BMP from view")
        self.button_view_save.pressed.connect(self.save_viewImage)
        self.button_view_load = QtWidgets.QPushButton(QtGui.QIcon(PATH_ROOT + 'icons/blue-document-import'), "", self.page_explorer)
        self.button_view_load.setMaximumWidth(25)
        self.button_view_load.setToolTip("Load from bmp")
        self.button_view_load.setStatusTip("Load BMP into view")
        self.button_view_load.pressed.connect(self.load_viewImage)

        #Tile Width
        self.tile_width = 8
        self.field_tile_width = lib.widget.LabeledSpinBox(self.page_explorer, labelText="width:", Vertical=True, isInt=True)
        self.field_tile_width.setStatusTip(f"Set tile width to {lib.datconv.numToStr(16, self.displayBase, self.displayAlphanumeric)}, {lib.datconv.numToStr(32, self.displayBase, self.displayAlphanumeric)} or {lib.datconv.numToStr(64, self.displayBase, self.displayAlphanumeric)} for some ZXA sprites")
        self.field_tile_width.setFont(self.font_caps)
        self.field_tile_width.setValue(self.tile_width)
        self.field_tile_width.setMinimum(1)
        self.field_tile_width.valueChanged.connect(lambda: self.value_update_Call("tile_width", int(self.field_tile_width.value()), True))
        self.field_tile_width.valueChanged.connect(self.file_content_gfx.fitInView2)

        #Tile Height
        self.tile_height = 8
        self.field_tile_height = lib.widget.LabeledSpinBox(self.page_explorer, labelText="height:", Vertical=True, isInt=True)
        self.field_tile_height.setFont(self.font_caps)
        self.field_tile_height.setValue(self.tile_height)
        self.field_tile_height.setMinimum(1)
        self.field_tile_height.valueChanged.connect(lambda: self.value_update_Call("tile_height", int(self.field_tile_height.value()), True)) 
        self.field_tile_height.valueChanged.connect(self.file_content_gfx.fitInView2)

        #Tiles Per row
        self.tiles_per_row = 8
        self.field_tiles_per_row = lib.widget.LabeledSpinBox(self.page_explorer, labelText="columns:", Vertical=True, isInt=True)
        self.field_tiles_per_row.setSizePolicy(QtWidgets.QSizePolicy.Policy.Expanding, QtWidgets.QSizePolicy.Policy.Fixed)
        self.field_tiles_per_row.setFont(self.font_caps)
        self.field_tiles_per_row.setValue(self.tiles_per_row)
        self.field_tiles_per_row.setMinimum(1)
        self.field_tiles_per_row.valueChanged.connect(lambda: self.value_update_Call("tiles_per_row", int(self.field_tiles_per_row.value()), True))
        self.field_tiles_per_row.valueChanged.connect(self.file_content_gfx.fitInView2)

        #Tiles Per Column
        self.tiles_per_column = 8
        self.field_tiles_per_column = lib.widget.LabeledSpinBox(self.page_explorer, labelText="rows:", Vertical=True, isInt=True)
        self.field_tiles_per_column.setSizePolicy(QtWidgets.QSizePolicy.Policy.Expanding, QtWidgets.QSizePolicy.Policy.Fixed)
        self.field_tiles_per_column.setFont(self.font_caps)
        self.field_tiles_per_column.setValue(self.tiles_per_column)
        self.field_tiles_per_column.setMinimum(1)
        self.field_tiles_per_column.valueChanged.connect(lambda: self.value_update_Call("tiles_per_column", int(self.field_tiles_per_column.value()), True))
        self.field_tiles_per_column.valueChanged.connect(self.file_content_gfx.fitInView2)

        self.layout_tile_settings = QtWidgets.QHBoxLayout()
        self.layout_tile_settings.addWidget(self.field_tile_width)
        self.layout_tile_settings.addWidget(self.field_tile_height)
        self.layout_tile_settings.addWidget(self.field_tiles_per_row)
        self.layout_tile_settings.addWidget(self.field_tiles_per_column)

        self.dropdown_gfx_index = QtWidgets.QComboBox(self.page_explorer)
        self.dropdown_gfx_index.setPlaceholderText("no section entries")
        self.dropdown_gfx_index.setToolTip("Choose index")
        self.dropdown_gfx_index.setStatusTip("Select the object index to go to in gfx file")
        self.dropdown_gfx_index.currentIndexChanged.connect(lambda: self.treeCall())
        self.dropdown_gfx_subindex = QtWidgets.QComboBox(self.page_explorer)
        self.dropdown_gfx_subindex.setPlaceholderText("no sub-entries")
        self.dropdown_gfx_subindex.setToolTip("Choose sub-index")
        self.dropdown_gfx_subindex.setStatusTip("Select the image index to go to in gfx object")
        self.dropdown_gfx_subindex.currentIndexChanged.connect(lambda: self.treeCall())

        self.checkbox_depthUpdate = QtWidgets.QCheckBox(self.page_explorer)
        self.checkbox_depthUpdate.setStatusTip("Update depth to match palette size")
        self.checkbox_depthUpdate.setChecked(True)
        self.checkbox_depthUpdate.checkStateChanged.connect(lambda: self.treeCall())

        self.label_depthUpdate = QtWidgets.QLabel(self.page_explorer)
        self.label_depthUpdate.setText("Guess correct depth")

        self.layout_other_settings = QtWidgets.QGridLayout()
        self.layout_other_settings.addWidget(self.checkbox_depthUpdate, 0,0, QtCore.Qt.AlignmentFlag.AlignRight)
        self.layout_other_settings.addWidget(self.label_depthUpdate, 0,1)
        self.layout_other_settings.addWidget(self.dropdown_gfx_index, 1,0)
        self.layout_other_settings.addWidget(self.dropdown_gfx_subindex, 1,1)

        #Palettes
        for i in range(256): #setup default palette
            setattr(self, f"button_palettepick_{i}", lib.widget.HoldButton(self.page_explorer))
            button_palettepick: lib.widget.HoldButton = getattr(self, f"button_palettepick_{i}")
            button_palettepick.allow_press = True
            button_palettepick.press_quick_threshold = 1
            button_palettepick.setStyleSheet(f"background-color: #{self.gfx_palette[i]:08x}; color: white;")
            button_palettepick.setMaximumSize(10, 10)
            self.layout_colorpick.addWidget(button_palettepick, int(i/16), int(i%16))
            button_palettepick.held.connect(lambda hold, press=None, color_index=i: self.colorpickCall(color_index, press, hold))
            button_palettepick.pressed_quick.connect(lambda press, hold=None, color_index=i: self.colorpickCall(color_index, press, hold))

        self.dropdown_gfx_palette = QtWidgets.QComboBox(self.page_explorer)
        self.dropdown_gfx_palette.addItems(["Default Palette", "Font Palette", "Sprites Palette", "Grayscale", "Grayscale Alt"]) # order of names is determined by self.GFX_PALETTES
        self.dropdown_gfx_palette.setToolTip("Choose palette")
        self.dropdown_gfx_palette.setStatusTip("Select the color palette preset that you want to use to render images")
        self.dropdown_gfx_palette.currentIndexChanged.connect(lambda: self.setPalette(self.GFX_PALETTES[self.dropdown_gfx_palette.currentIndex()])) # Update gfx with current depth
        self.dropdown_gfx_palette.currentIndexChanged.connect(lambda: self.treeCall())

        self.layout_palette_settings = QtWidgets.QHBoxLayout()
        self.layout_palette_settings.addWidget(self.dropdown_gfx_palette)

        self.layout_gfx_settings = QtWidgets.QVBoxLayout()
        self.layout_gfx_settings.addItem(self.layout_tile_settings)
        self.layout_gfx_settings.addItem(self.layout_other_settings)
        self.layout_gfx_settings.addItem(self.layout_palette_settings)

        #OAM
        self.dropdown_oam_entry = QtWidgets.QComboBox(self.page_explorer)
        self.dropdown_oam_entry.setPlaceholderText("no oam entries")
        self.dropdown_oam_entry.setToolTip("Choose entry")
        self.dropdown_oam_entry.setStatusTip("Select the OAM entry to load")
        self.dropdown_oam_entry.currentIndexChanged.connect(lambda: self.treeCall(addr_disabled=True))

        self.tabs_oam = QtWidgets.QTabWidget(self.page_explorer)
        self.page_oam_frames = QtWidgets.QWidget(self.tabs_oam)
        self.page_oam_frames.setLayout(QtWidgets.QGridLayout())
        self.page_oam_anims = QtWidgets.QWidget(self.tabs_oam)
        self.page_oam_anims.setLayout(QtWidgets.QGridLayout())
        self.tabs_oam.addTab(self.page_oam_frames, "Frames")
        self.tabs_oam.addTab(self.page_oam_anims, "Animations")
        self.tabs_oam.currentChanged.connect(lambda: self.treeCall(addr_disabled=True))

        self.dropdown_oam_anim = QtWidgets.QComboBox(self.page_oam_anims)
        self.dropdown_oam_anim.setPlaceholderText("no animation entries")
        self.dropdown_oam_anim.setToolTip("Choose animation")
        self.dropdown_oam_anim.setStatusTip("Select the animation to load")
        self.dropdown_oam_anim.currentIndexChanged.connect(lambda: self.treeCall(addr_disabled=True))

        self.dropdown_oam_animFrame = QtWidgets.QComboBox(self.page_explorer)
        self.dropdown_oam_animFrame.setPlaceholderText("no animation frames")
        self.dropdown_oam_animFrame.setToolTip("Choose frame")
        self.dropdown_oam_animFrame.setStatusTip("Select the animation frame to load")
        self.dropdown_oam_animFrame.currentIndexChanged.connect(lambda: self.treeCall(addr_disabled=True))

        self.field_oam_animFrameId = lib.widget.BetterSpinBox(self.page_oam_anims)
        self.field_oam_animFrameId.setToolTip("Frame Id")
        self.field_oam_animFrameId.setStatusTip("Frame index as seen in the frame editing tab")
        self.field_oam_animFrameId.isInt = True
        self.field_oam_animFrameId.setRange(0, 0xFF)
        self.field_oam_animFrameId.valueChanged.connect(lambda: self.button_file_save.setEnabled(True))
        self.field_oam_animFrameId.valueChanged.connect(lambda: self.treeCall(addr_disabled=True))

        self.field_oam_animFrameDuration = lib.widget.BetterSpinBox(self.page_oam_anims)
        self.field_oam_animFrameDuration.setToolTip("Duration (Frames)")
        self.field_oam_animFrameDuration.setStatusTip("Duration of current frame; After the first frame, 0xFE and 0xFF are treated as loop and end")
        self.field_oam_animFrameDuration.isInt = True
        self.field_oam_animFrameDuration.setRange(0, 0xFF)
        self.field_oam_animFrameDuration.valueChanged.connect(lambda: self.button_file_save.setEnabled(True))
        self.field_oam_animFrameDuration.valueChanged.connect(lambda: self.treeCall(addr_disabled=True))

        self.button_oam_animFrameAdd = QtWidgets.QPushButton("Add Frame", self.page_oam_anims)
        self.button_oam_animFrameAdd.pressed.connect(lambda: self.treeCall(addr_disabled=True))

        self.button_oam_animFrameRemove = QtWidgets.QPushButton("Remove Frame", self.page_oam_anims)
        self.button_oam_animFrameRemove.pressed.connect(lambda: self.treeCall(addr_disabled=True))

        self.checkbox_oam_animLoop = QtWidgets.QCheckBox(self.page_oam_anims)
        self.checkbox_oam_animLoop.setText("Loop")
        self.checkbox_oam_animLoop.setToolTip("Loop")
        self.checkbox_oam_animLoop.setStatusTip("Enable/Disable animation loop point")
        self.checkbox_oam_animLoop.checkStateChanged.connect(lambda: self.button_file_save.setEnabled(True))
        self.checkbox_oam_animLoop.checkStateChanged.connect(lambda: self.field_oam_animLoopStart.setEnabled(self.checkbox_oam_animLoop.isChecked()))

        self.field_oam_animLoopStart = lib.widget.BetterSpinBox(self.page_oam_anims)
        self.field_oam_animLoopStart.setToolTip("Loop Start")
        self.field_oam_animLoopStart.setStatusTip("Frame index to jump to at the end of animation")
        self.field_oam_animLoopStart.isInt = True
        self.field_oam_animLoopStart.setRange(0, 0xFF)
        self.field_oam_animLoopStart.valueChanged.connect(lambda: self.button_file_save.setEnabled(True))

        self.button_oam_animToStart = QtWidgets.QPushButton(QtGui.QIcon(PATH_ROOT + 'icons/control-skip-180'), "", self.page_oam_anims)
        self.button_oam_animToStart.setToolTip("To Start")
        self.button_oam_animToStart.pressed.connect(lambda: self.button_oam_animPlay.autoPause())
        self.button_oam_animToStart.pressed.connect(lambda: self.dropdown_oam_animFrame.setCurrentIndex(0))

        self.button_oam_animPlay = lib.widget.PlayButton(self.page_oam_anims)
        self.button_oam_animPlay.setToolTip("Play/Pause")
        self.button_oam_animPlay.frameRequested.connect(self.OAM_playAnimFrame)

        self.button_oam_animToEnd = QtWidgets.QPushButton(QtGui.QIcon(PATH_ROOT + 'icons/control-skip'), "", self.page_oam_anims)
        self.button_oam_animToEnd.setToolTip("To End")
        self.button_oam_animToEnd.pressed.connect(lambda: self.button_oam_animPlay.autoPause())
        self.button_oam_animToEnd.pressed.connect(lambda: self.dropdown_oam_animFrame.setCurrentIndex(self.dropdown_oam_animFrame.count()-1))

        self.dropdown_oam_objFrame = QtWidgets.QComboBox(self.page_explorer)
        self.dropdown_oam_objFrame.setPlaceholderText("no OAM frames")
        self.dropdown_oam_objFrame.setToolTip("Choose frame")
        self.dropdown_oam_objFrame.setStatusTip("Select the OAM frame to load")
        self.dropdown_oam_objFrame.currentIndexChanged.connect(lambda: self.treeCall(addr_disabled=True))

        self.dropdown_oam_obj = QtWidgets.QComboBox(self.page_oam_frames) #temporary until gfx interface implemented
        self.dropdown_oam_obj.previousIndex = 0
        self.dropdown_oam_obj.setPlaceholderText("no objects")
        self.dropdown_oam_obj.setToolTip("Choose object")
        self.dropdown_oam_obj.setStatusTip("Select the object to edit")
        self.dropdown_oam_obj.currentIndexChanged.connect(lambda: self.treeCall(addr_disabled=True))

        self.button_oam_objSelect = QtWidgets.QPushButton("Select current object", self.page_oam_frames)
        self.button_oam_objSelect.pressed.connect(lambda: self.treeCall(addr_disabled=True))

        self.button_oam_objAdd = QtWidgets.QPushButton("Add object", self.page_oam_frames)
        self.button_oam_objAdd.pressed.connect(lambda: self.treeCall(addr_disabled=True))

        self.button_oam_objRemove = QtWidgets.QPushButton("Remove object", self.page_oam_frames)
        self.button_oam_objRemove.pressed.connect(lambda: self.treeCall(addr_disabled=True))

        self.field_objTileId = lib.widget.BetterSpinBox(self.page_oam_frames)
        self.field_objTileId.setToolTip("Tile Id (OAM)")
        self.field_objTileId.setStatusTip("OAM tile id is half the value of VRAM tile id")
        self.field_objTileId.isInt = True
        self.field_objTileId.setRange(0, 0x3FF)
        self.field_objTileId.valueChanged.connect(lambda: self.button_file_save.setEnabled(True))
        self.field_objTileId.valueChanged.connect(lambda: self.OAM_updateItemGFX(self.dropdown_oam_obj.currentIndex(), item=self.file_content_oam.item_current))

        self.checkbox_objFlipH = QtWidgets.QCheckBox(self.page_oam_frames)
        self.checkbox_objFlipH.setText("Flip H")
        self.checkbox_objFlipH.checkStateChanged.connect(lambda: self.button_file_save.setEnabled(True))
        self.checkbox_objFlipH.checkStateChanged.connect(lambda: self.file_content_oam.item_current.setPixmap(
            self.file_content_oam.item_current.pixmap().transformed(QtGui.QTransform().scale(-1,1))))

        self.checkbox_objFlipV = QtWidgets.QCheckBox(self.page_oam_frames)
        self.checkbox_objFlipV.setText("Flip V")
        self.checkbox_objFlipV.checkStateChanged.connect(lambda: self.button_file_save.setEnabled(True))
        self.checkbox_objFlipV.checkStateChanged.connect(lambda: self.file_content_oam.item_current.setPixmap(
            self.file_content_oam.item_current.pixmap().transformed(QtGui.QTransform().scale(1,-1))))

        self.slider_objSizeIndex = lib.widget.LabeledSlider(self.page_oam_frames, 0, 3, interval=1, orientation=QtCore.Qt.Orientation.Horizontal, labels=["1x1", "2x2", "4x4", "8x8"])
        self.slider_objSizeIndex.setMaximumSize(260, 60)
        self.slider_objSizeIndex.setToolTip("Size increment")
        self.slider_objSizeIndex.sl.valueChanged.connect(lambda: self.button_file_save.setEnabled(True))
        self.slider_objSizeIndex.sl.valueChanged.connect(lambda: self.OAM_updateItemGFX(self.dropdown_oam_obj.currentIndex(), item=self.file_content_oam.item_current))

        self.radio_objShapeSquare = QtWidgets.QRadioButton()
        self.radio_objShapeSquare.setText("Square")
        self.radio_objShapeSquare.toggled.connect(lambda: self.button_file_save.setEnabled(True))
        self.radio_objShapeWide = QtWidgets.QRadioButton()
        self.radio_objShapeWide.setText("Wide")
        self.radio_objShapeWide.toggled.connect(lambda: self.button_file_save.setEnabled(True))
        self.radio_objShapeTall = QtWidgets.QRadioButton()
        self.radio_objShapeTall.setText("Tall")
        self.radio_objShapeTall.toggled.connect(lambda: self.button_file_save.setEnabled(True))
        self.radio_objShapeProhibit = QtWidgets.QRadioButton()
        self.radio_objShapeProhibit.setText("Prohibited")
        self.radio_objShapeProhibit.toggled.connect(lambda: self.button_file_save.setEnabled(True))

        self.buttonGroup_oam_objShape = QtWidgets.QButtonGroup(self.page_oam_frames)
        self.buttonGroup_oam_objShape.addButton(self.radio_objShapeSquare, 0)
        self.buttonGroup_oam_objShape.addButton(self.radio_objShapeWide, 1)
        self.buttonGroup_oam_objShape.addButton(self.radio_objShapeTall, 2)
        self.buttonGroup_oam_objShape.addButton(self.radio_objShapeProhibit, 3)
        self.buttonGroup_oam_objShape.idReleased.connect(lambda: self.slider_objSizeIndex.setLabels(lib.oam.SPRITE_DIMENSIONS[self.buttonGroup_oam_objShape.checkedId()]))
        self.buttonGroup_oam_objShape.idReleased.connect(lambda: self.OAM_updateItemGFX(self.dropdown_oam_obj.currentIndex(), item=self.file_content_oam.item_current))

        self.group_oam_objShape = QtWidgets.QGroupBox(self.page_oam_frames)
        self.group_oam_objShape.setTitle("Shape")
        self.group_oam_objShape.setLayout(QtWidgets.QVBoxLayout())
        self.group_oam_objShape.layout().addWidget(self.radio_objShapeSquare)
        self.group_oam_objShape.layout().addWidget(self.radio_objShapeWide)
        self.group_oam_objShape.layout().addWidget(self.radio_objShapeTall)
        self.group_oam_objShape.layout().addWidget(self.radio_objShapeProhibit)

        self.slider_obj3DHeightIndex = lib.widget.LabeledSlider(self.page_oam_frames, 0, 3, interval=1, orientation=QtCore.Qt.Orientation.Horizontal, labels=["0x1", "0x2", "0x4", "0x8"])
        self.slider_obj3DHeightIndex.setMaximumSize(260, 60)
        self.slider_obj3DHeightIndex.setToolTip("Height increment")
        self.slider_obj3DHeightIndex.sl.valueChanged.connect(lambda: self.button_file_save.setEnabled(True))
        self.slider_obj3DHeightIndex.sl.valueChanged.connect(lambda: self.OAM_updateItemGFX(self.dropdown_oam_obj.currentIndex(), item=self.file_content_oam.item_current))
        self.slider_obj3DHeightIndex.hide()

        self.slider_obj3DTileWidth = lib.widget.LabeledSlider(self.page_oam_frames, 0, 3, interval=1, orientation=QtCore.Qt.Orientation.Horizontal, labels=["0x8", "0x10", "0x20", "0x40"])
        self.slider_obj3DTileWidth.setMaximumSize(260, 60)
        self.slider_obj3DTileWidth.setToolTip("Tile width increment")
        self.slider_obj3DTileWidth.sl.valueChanged.connect(lambda: self.button_file_save.setEnabled(True))
        self.slider_obj3DTileWidth.sl.valueChanged.connect(lambda: self.OAM_updateItemGFX(self.dropdown_oam_obj.currentIndex(), item=self.file_content_oam.item_current))
        self.slider_obj3DTileWidth.hide()

        self.field_objX = lib.widget.BetterSpinBox(self.page_oam_frames)
        self.field_objX.setToolTip("X")
        self.field_objX.isInt = True
        self.field_objX.setRange(-128, 127)
        self.field_objX.valueChanged.connect(lambda: self.button_file_save.setEnabled(True))
        self.field_objX.valueChanged.connect(lambda: self.file_content_oam.item_current.setX(self.field_objX.value()))
        self.field_objY = lib.widget.BetterSpinBox(self.page_oam_frames)
        self.field_objY.setToolTip("Y")
        self.field_objY.isInt = True
        self.field_objY.setRange(-128, 127)
        self.field_objY.valueChanged.connect(lambda: self.button_file_save.setEnabled(True))
        self.field_objY.valueChanged.connect(lambda: self.file_content_oam.item_current.setY(self.field_objY.value()))

        self.file_content_oam = lib.widget.OAMView(self.page_explorer)
        self.file_content_oam.setSizePolicy(QtWidgets.QSizePolicy.Policy.Ignored, QtWidgets.QSizePolicy.Policy.Expanding)
        self.file_content.addWidget(self.file_content_oam)

        self.layout_oam_navigation = QtWidgets.QGridLayout()
        self.layout_oam_navigation.addWidget(self.dropdown_oam_entry, 0, 0)
        self.page_oam_anims.layout().addWidget(self.dropdown_oam_anim, 0, 0, 1, 3)
        self.page_oam_anims.layout().addWidget(self.dropdown_oam_animFrame, 0, 3)
        self.page_oam_anims.layout().addWidget(self.field_oam_animFrameId, 1, 3)
        self.page_oam_anims.layout().addWidget(self.button_oam_animFrameAdd, 1, 4, 1, 2)
        self.page_oam_anims.layout().addWidget(self.field_oam_animFrameDuration, 2, 3)
        self.page_oam_anims.layout().addWidget(self.button_oam_animFrameRemove, 2, 4, 1, 2)
        self.page_oam_anims.layout().addWidget(self.checkbox_oam_animLoop, 1, 0)
        self.page_oam_anims.layout().addWidget(self.field_oam_animLoopStart, 2, 0)
        self.page_oam_anims.layout().addWidget(self.button_oam_animToStart, 3, 0, 1, 2)
        self.page_oam_anims.layout().addWidget(self.button_oam_animPlay, 3, 2, 1, 2)
        self.page_oam_anims.layout().addWidget(self.button_oam_animToEnd, 3, 4, 1, 2)
        self.page_oam_frames.layout().addWidget(self.dropdown_oam_objFrame, 0, 0, 1, 2)
        self.page_oam_frames.layout().addWidget(self.dropdown_oam_obj, 0, 2)
        self.page_oam_frames.layout().addWidget(self.button_oam_objAdd, 0, 3)
        self.page_oam_frames.layout().addWidget(self.field_objTileId, 1, 0, 1, 2)
        self.page_oam_frames.layout().addWidget(self.button_oam_objSelect, 1, 2)
        self.page_oam_frames.layout().addWidget(self.button_oam_objRemove, 1, 3)
        self.page_oam_frames.layout().addWidget(self.checkbox_objFlipH, 2, 0, 1, 2)
        self.page_oam_frames.layout().addWidget(self.checkbox_objFlipV, 3, 0, 1, 2)
        self.page_oam_frames.layout().addWidget(self.slider_objSizeIndex, 4, 0, 1, 2)
        self.page_oam_frames.layout().addWidget(self.group_oam_objShape, 4, 2, 1, 2)
        self.page_oam_frames.layout().addWidget(self.slider_obj3DHeightIndex, 4, 0, 1, 2)
        self.page_oam_frames.layout().addWidget(self.slider_obj3DTileWidth, 4, 2, 1, 2)
        self.page_oam_frames.layout().addWidget(self.field_objX, 5, 0, 1, 2)
        self.page_oam_frames.layout().addWidget(self.field_objY, 5, 2, 1, 2)

        #Palette Animation
        self.dropdown_panm_entry = QtWidgets.QComboBox(self.page_explorer)
        self.dropdown_panm_entry.setPlaceholderText("no animations")
        self.dropdown_panm_entry.setToolTip("Choose palette animation")
        self.dropdown_panm_entry.setStatusTip("Palette animations for mavericks. 0=evil; 1=patrol; 2=alert")
        self.dropdown_panm_entry.currentIndexChanged.connect(lambda: self.treeCall(addr_disabled=True))
        self.dropdown_panm_oamEntry = QtWidgets.QComboBox(self.page_explorer)
        self.dropdown_panm_oamEntry.setPlaceholderText("no entries to preview")
        self.dropdown_panm_oamEntry.setToolTip("Choose oam entry")
        self.dropdown_panm_oamEntry.setStatusTip("OAM entry to use when previewing palette.")
        self.dropdown_panm_oamEntry.currentIndexChanged.connect(lambda: self.treeCall(addr_disabled=True))

        self.dropdown_panm_frame = QtWidgets.QComboBox(self.page_explorer)
        self.dropdown_panm_frame.setPlaceholderText("no frames")
        self.dropdown_panm_frame.setToolTip("Choose animation frame")
        self.dropdown_panm_frame.setStatusTip("Each frame overwrites two colors from a 16-color palette")
        self.dropdown_panm_frame.currentIndexChanged.connect(lambda: self.treeCall(addr_disabled=True))

        self.layout_panm = QtWidgets.QGridLayout()

        self.field_panm_frameId = lib.widget.BetterSpinBox(self.page_explorer)
        self.field_panm_frameId.setToolTip("Frame")
        self.field_panm_frameId.isInt = True
        self.field_panm_frameId.setRange(0x00, 0xFF)
        self.field_panm_frameId.valueChanged.connect(lambda: self.button_file_save.setEnabled(True))
        self.field_panm_frameDuration = lib.widget.BetterSpinBox(self.page_explorer)
        self.field_panm_frameDuration.setToolTip("Duration")
        self.field_panm_frameDuration.isInt = True
        self.field_panm_frameDuration.setRange(0x00, 0xFF)
        self.field_panm_frameDuration.valueChanged.connect(lambda: self.button_file_save.setEnabled(True))
        self.checkbox_panm_loop = QtWidgets.QCheckBox(self.page_explorer)
        self.checkbox_panm_loop.setText("Loop")
        self.checkbox_panm_loop.setToolTip("Loop On/Off")
        self.checkbox_panm_loop.checkStateChanged.connect(lambda: self.field_panm_loopStart.setEnabled(self.checkbox_panm_loop.isChecked()))
        self.checkbox_panm_loop.checkStateChanged.connect(lambda: self.button_file_save.setEnabled(True))
        self.field_panm_loopStart = lib.widget.BetterSpinBox(self.page_explorer)
        self.field_panm_loopStart.setToolTip("Loop Start")
        self.field_panm_loopStart.isInt = True
        self.field_panm_loopStart.setRange(0x00, 0xFF)
        self.field_panm_loopStart.valueChanged.connect(lambda: self.button_file_save.setEnabled(True))

        self.label_panm_colorSlots = QtWidgets.QLabel("Color slots", self.page_explorer)
        self.label_panm_colorSlots.setMaximumHeight(50)
        self.label_panm_colorSlots.setAlignment(QtCore.Qt.AlignmentFlag.AlignBottom)
        self.field_panm_colorSlot0 = lib.widget.BetterSpinBox(self.page_explorer)
        self.field_panm_colorSlot0.setToolTip("Color Slot 0")
        self.field_panm_colorSlot0.setStatusTip("The index of the first color to overwrite in a 16-color palette")
        self.field_panm_colorSlot0.isInt = True
        self.field_panm_colorSlot0.setRange(0x00, 0xFF)
        self.field_panm_colorSlot0.valueChanged.connect(lambda: self.button_file_save.setEnabled(True))
        self.field_panm_colorSlot1 = lib.widget.BetterSpinBox(self.page_explorer)
        self.field_panm_colorSlot1.setStatusTip("The index of the second color to overwrite in a 16-color palette")
        self.field_panm_colorSlot1.setToolTip("Color Slot 1")
        self.field_panm_colorSlot1.isInt = True
        self.field_panm_colorSlot1.setRange(0x00, 0xFF)
        self.field_panm_colorSlot1.valueChanged.connect(lambda: self.button_file_save.setEnabled(True))

        self.gfx_view_panm = lib.widget.View(self.page_explorer)
        self.gfx_view_panm.hide()

        self.layout_panm.addWidget(self.dropdown_panm_oamEntry, 0, 0)
        self.layout_panm.addWidget(self.dropdown_panm_entry, 0, 1)
        self.layout_panm.addWidget(self.dropdown_panm_frame, 3, 1)
        self.layout_panm.addWidget(self.field_panm_frameId, 4, 1)
        self.layout_panm.addWidget(self.field_panm_frameDuration, 5, 1)
        self.layout_panm.addWidget(self.checkbox_panm_loop, 1, 1)
        self.layout_panm.addWidget(self.field_panm_loopStart, 2, 1)
        self.layout_panm.addWidget(self.label_panm_colorSlots, 3, 0)
        self.layout_panm.addWidget(self.field_panm_colorSlot0, 4, 0)
        self.layout_panm.addWidget(self.field_panm_colorSlot1, 5, 0)
        self.file_content.addWidget(self.gfx_view_panm)
        self.layout_panm.setSpacing(3)

        #Font
        self.field_font_charCount = lib.widget.LabeledSpinBox(self.page_explorer, labelText="char count:", Vertical=True, isInt=True)
        self.field_font_charCount.setFont(self.font_caps)
        self.field_font_charCount.setMinimum(0)
        self.field_font_charCount.valueChanged.connect(lambda: self.button_file_save.setEnabled(True))

        self.field_font_width = lib.widget.LabeledSpinBox(self.page_explorer, labelText="char width:", Vertical=True, isInt=True)
        self.field_font_width.setFont(self.font_caps)
        self.field_font_width.setMinimum(0)
        self.field_font_width.setStatusTip("Make sure that this is an even number to prevent the game from crashing")
        self.field_font_width.valueChanged.connect(lambda: self.treeCall())
        self.field_font_width.valueChanged.connect(lambda: self.button_file_save.setEnabled(True))
        self.field_font_width.valueChanged.connect(self.file_content_gfx.fitInView2)

        self.field_font_height = lib.widget.LabeledSpinBox(self.page_explorer, labelText="char height:", Vertical=True, isInt=True)
        self.field_font_height.setFont(self.font_caps)
        self.field_font_height.setMinimum(0)
        self.field_font_height.valueChanged.connect(lambda: self.treeCall())
        self.field_font_height.valueChanged.connect(lambda: self.button_file_save.setEnabled(True))
        self.field_font_height.valueChanged.connect(self.file_content_gfx.fitInView2)

        self.label_font_indexingSpace = QtWidgets.QLabel(self.page_explorer)
        self.label_font_indexingSpace.setText("indexing space: ")

        self.label_font_size = QtWidgets.QLabel(self.page_explorer)
        self.label_font_size.setText("font size: ")

        self.label_font_unusedStr = QtWidgets.QLabel(self.page_explorer)
        self.label_font_unusedStr.setText("unused string: ")

        self.layout_editzone_row0.addWidget(self.button_file_save)
        self.layout_editzone_row0.addWidget(self.button_view_save)
        self.layout_editzone_row0.addWidget(self.button_view_load)
        self.layout_editzone_row0.addWidget(self.label_file_size)
        self.layout_editzone_row0.addWidget(self.dropdown_gfx_depth)
        self.layout_editzone_row0.addWidget(self.field_address)
        
        self.layout_editzone_row1.addWidget(self.widget_colorpick)
        self.layout_editzone_row1.addItem(self.layout_gfx_settings)
        self.layout_editzone_row1.addItem(self.layout_oam_navigation)

        self.layout_editzone_row2.addItem(self.layout_panm)
        self.layout_editzone_row2.addWidget(self.field_font_charCount)
        self.layout_editzone_row2.addWidget(self.field_font_width)
        self.layout_editzone_row2.addWidget(self.field_font_height)
        self.layout_editzone_row2.addWidget(self.tabs_oam)

        self.layout_editzone_row3.addWidget(self.label_font_indexingSpace)
        self.layout_editzone_row3.addWidget(self.label_font_size)
        self.layout_editzone_row3.addWidget(self.label_font_unusedStr)

        self.layout_editzone.addItem(self.layout_editzone_row0)
        self.layout_editzone.addItem(self.layout_editzone_row1)
        self.layout_editzone.addItem(self.layout_editzone_row2)
        self.layout_editzone.addItem(self.layout_editzone_row3)
        self.layout_editzone.addItem(self.file_content)


        #Sound Data Archive
        self.dialog_sdat = QtWidgets.QMainWindow(self)
        self.dialog_sdat.setWindowTitle("Sound Data Archive")
        self.dialog_sdat.setWindowIcon(QtGui.QIcon(PATH_ROOT + 'icons/speaker-volume'))
        self.dialog_sdat.resize(600, 400)
        self.dialog_sdat.setCentralWidget(QtWidgets.QWidget())
        self.dialog_sdat.centralWidget().setLayout(QtWidgets.QVBoxLayout())

        self.toolbar_sdat = lib.widget.Toolbar("SDAT Toolbar")
        self.dialog_sdat.addToolBar(self.toolbar_sdat)

        self.action_playSdat = QtGui.QAction(QtGui.QIcon(PATH_ROOT + 'icons/control'), "Play Sound", self)
        self.action_playSdat.setStatusTip("Play a SWAV or SSEQ")
        self.action_playSdat.triggered.connect(self.sdatControlCall)
        lib.sdat.player_info.finished.connect(lambda: self.action_playSdat.setIcon(QtGui.QIcon(PATH_ROOT + 'icons/control')))
        lib.sdat.player_info.finished.connect(lambda: self.action_playSdat.setText("Play Sound"))

        self.action_stopSdat = QtGui.QAction(QtGui.QIcon(PATH_ROOT + 'icons/control-stop-square'), "Stop Sound", self)
        self.action_stopSdat.setStatusTip("Stop Sound")
        self.action_stopSdat.triggered.connect(lambda: lib.sdat.stopSound())

        self.action_plotSdat = QtGui.QAction(QtGui.QIcon(PATH_ROOT + 'icons/blueprint--arrow'), "Plot Sound", self)
        self.action_plotSdat.setStatusTip("Plot current soud")
        self.action_plotSdat.triggered.connect(self.sdatPlotCall)

        self.toolbar_sdat.addActions([self.action_playSdat, self.action_stopSdat])
        if "matplotlib" in sys.modules:
            self.toolbar_sdat.addAction(self.action_plotSdat)

        self.page_sdat = QtWidgets.QWidget()
        self.page_sdat.setLayout(QtWidgets.QStackedLayout())
        self.dropdown_sdat = QtWidgets.QComboBox()
        self.dropdown_sdat.currentIndexChanged.connect(self.page_sdat.layout().setCurrentIndex)
        self.container_sdat_tracks = QtWidgets.QGroupBox()
        self.container_sdat_tracks.setTitle("Mute Tracks")
        self.container_sdat_tracks.setLayout(QtWidgets.QGridLayout())
        self.container_sdat_tracks.layout().setSpacing(0)
        self.button_sdat_tracks_on = QtWidgets.QPushButton("Unmute All", self.dialog_sdat)
        self.button_sdat_tracks_on.pressed.connect(lambda: self.mute_tracks(False))
        self.button_sdat_tracks_off = QtWidgets.QPushButton("Mute All", self.dialog_sdat)
        self.button_sdat_tracks_off.pressed.connect(lambda: self.mute_tracks(True))
        self.container_sdat_tracks.layout().addWidget(self.button_sdat_tracks_on, 0, 0, 1, 8)
        self.container_sdat_tracks.layout().addWidget(self.button_sdat_tracks_off, 0, 8, 1, 8)
        self.buttons_sdat_track: list[QtWidgets.QPushButton] = []
        for i in range(16):
            setattr(self, f"button_sdat_track_{i}", QtWidgets.QPushButton(str(i), self.dialog_sdat))
            button_sdat_track: QtWidgets.QPushButton = getattr(self, f"button_sdat_track_{i}")
            button_sdat_track.setMinimumWidth(15)
            button_sdat_track.setCheckable(True)
            self.container_sdat_tracks.layout().addWidget(button_sdat_track, 1, i)
            self.buttons_sdat_track.append(button_sdat_track)

        self.dialog_sdat.centralWidget().layout().addWidget(self.dropdown_sdat)
        self.dialog_sdat.centralWidget().layout().addWidget(self.container_sdat_tracks)
        self.dialog_sdat.centralWidget().layout().addWidget(self.page_sdat)

        self.trees_sdat: list[lib.widget.EditorTree] = []

        #VX
        self.field_vxHeader_length = lib.widget.LabeledSpinBox(self.page_explorer, labelText="Duration (frames): ", Vertical=True, isInt=True)
        self.field_vxHeader_length.setFont(self.font_caps)
        self.field_vxHeader_length.setRange(0x00000000, 0xFFFFFFFF) # prevent impossible values
        self.field_vxHeader_length.set_numfill(8)
        self.field_vxHeader_length.valueChanged.connect(lambda: self.button_file_save.setEnabled(True))

        self.field_vxHeader_framerate = lib.widget.LabeledSpinBox(self.page_explorer, labelText="Frame rate: ", Vertical=True, isInt=True)
        self.field_vxHeader_framerate.setDecimals(16) # increase precision to allow spinbox to respect range
        self.field_vxHeader_framerate.setRange(0x00000000,MAX_1616) # prevent impossible values (max is ffff.ffff)
        #self.field_vxHeader_framerate.set_numfill(8)
        self.field_vxHeader_framerate.valueChanged.connect(lambda: self.button_file_save.setEnabled(True))

        self.field_vxHeader_frameSizeMax = lib.widget.LabeledSpinBox(self.page_explorer, labelText="Maximal frame data size: ", Vertical=True, isInt=True)
        self.field_vxHeader_frameSizeMax.setFont(self.font_caps)
        self.field_vxHeader_frameSizeMax.setRange(0x00000000, 0xFFFFFFFF) # prevent impossible values
        self.field_vxHeader_frameSizeMax.set_numfill(8)
        self.field_vxHeader_frameSizeMax.valueChanged.connect(lambda: self.button_file_save.setEnabled(True))

        self.layout_vx_framesHeader = QtWidgets.QHBoxLayout()
        self.layout_vx_framesHeader.addWidget(self.field_vxHeader_length)
        self.layout_vx_framesHeader.addWidget(self.field_vxHeader_framerate)
        self.layout_vx_framesHeader.addWidget(self.field_vxHeader_frameSizeMax)

        self.field_vxHeader_streamCount = lib.widget.LabeledSpinBox(self.page_explorer, labelText="Audio stream count: ", Vertical=True, isInt=True)
        self.field_vxHeader_streamCount.setFont(self.font_caps)
        self.field_vxHeader_streamCount.setRange(0x00000000, 0xFFFFFFFF) # prevent impossible values
        self.field_vxHeader_streamCount.set_numfill(8)
        self.field_vxHeader_streamCount.valueChanged.connect(lambda: self.button_file_save.setEnabled(True))

        self.field_vxHeader_sampleRate = lib.widget.LabeledSpinBox(self.page_explorer, labelText="Sound sample rate (Hz): ", Vertical=True, isInt=True)
        self.field_vxHeader_sampleRate.setFont(self.font_caps)
        self.field_vxHeader_sampleRate.setRange(0x00000000, 0xFFFFFFFF) # prevent impossible values
        self.field_vxHeader_sampleRate.set_numfill(8)
        self.field_vxHeader_sampleRate.valueChanged.connect(lambda: self.button_file_save.setEnabled(True))

        self.field_vxHeader_audioExtraDataOffset = lib.widget.LabeledSpinBox(self.page_explorer, labelText="Extra audio data offset: ", Vertical=True, isInt=True)
        self.field_vxHeader_audioExtraDataOffset.setFont(self.font_caps)
        self.field_vxHeader_audioExtraDataOffset.setRange(0x00000000, 0xFFFFFFFF) # prevent impossible values
        self.field_vxHeader_audioExtraDataOffset.set_numfill(8)
        self.field_vxHeader_audioExtraDataOffset.valueChanged.connect(lambda: self.button_file_save.setEnabled(True))

        self.layout_vx_soundHeader = QtWidgets.QHBoxLayout()
        self.layout_vx_soundHeader.addWidget(self.field_vxHeader_streamCount)
        self.layout_vx_soundHeader.addWidget(self.field_vxHeader_sampleRate)
        self.layout_vx_soundHeader.addWidget(self.field_vxHeader_audioExtraDataOffset)

        self.field_vxHeader_width = lib.widget.LabeledSpinBox(self.page_explorer, labelText="Frame width (pixels): ", Vertical=True, isInt=True)
        self.field_vxHeader_width.setFont(self.font_caps)
        self.field_vxHeader_width.setRange(0x00000000, 0xFFFFFFFF) # prevent impossible values
        self.field_vxHeader_width.set_numfill(8)
        self.field_vxHeader_width.valueChanged.connect(lambda: self.button_file_save.setEnabled(True))

        self.field_vxHeader_height = lib.widget.LabeledSpinBox(self.page_explorer, labelText="Frame height (pixels): ", Vertical=True, isInt=True)
        self.field_vxHeader_height.setFont(self.font_caps)
        self.field_vxHeader_height.setRange(0x00000000, 0xFFFFFFFF) # prevent impossible values
        self.field_vxHeader_height.set_numfill(8)
        self.field_vxHeader_height.valueChanged.connect(lambda: self.button_file_save.setEnabled(True))

        self.layout_vx_frameSize = QtWidgets.QHBoxLayout()
        self.layout_vx_frameSize.addWidget(self.field_vxHeader_width)
        self.layout_vx_frameSize.addWidget(self.field_vxHeader_height)

        self.field_vxHeader_quantizer = lib.widget.LabeledSpinBox(self.page_explorer, labelText="Quantiser: ", Vertical=True, isInt=True)
        self.field_vxHeader_quantizer.setFont(self.font_caps)
        self.field_vxHeader_quantizer.setRange(0x00000000, 0xFFFFFFFF) # prevent impossible values
        self.field_vxHeader_quantizer.set_numfill(8)
        self.field_vxHeader_quantizer.valueChanged.connect(lambda: self.button_file_save.setEnabled(True))

        self.field_vxHeader_seekTableOffset = lib.widget.LabeledSpinBox(self.page_explorer, labelText="Seek table offset: ", Vertical=True, isInt=True)
        self.field_vxHeader_seekTableOffset.setFont(self.font_caps)
        self.field_vxHeader_seekTableOffset.setRange(0x00000000, 0xFFFFFFFF) # prevent impossible values
        self.field_vxHeader_seekTableOffset.set_numfill(8)
        self.field_vxHeader_seekTableOffset.valueChanged.connect(lambda: self.button_file_save.setEnabled(True))

        self.field_vxHeader_seekTableEntryCount = lib.widget.LabeledSpinBox(self.page_explorer, labelText="Seek table entry count: ", Vertical=True, isInt=True)
        self.field_vxHeader_seekTableEntryCount.setFont(self.font_caps)
        self.field_vxHeader_seekTableEntryCount.setRange(0x00000000, 0xFFFFFFFF) # prevent impossible values
        self.field_vxHeader_seekTableEntryCount.set_numfill(8)
        self.field_vxHeader_seekTableEntryCount.valueChanged.connect(lambda: self.button_file_save.setEnabled(True))

        self.layout_vx_seekTable = QtWidgets.QHBoxLayout()
        self.layout_vx_seekTable.addWidget(self.field_vxHeader_seekTableOffset)
        self.layout_vx_seekTable.addWidget(self.field_vxHeader_seekTableEntryCount)

        self.file_content.addItem(self.layout_vx_framesHeader)
        self.file_content.addItem(self.layout_vx_soundHeader)
        self.file_content.addItem(self.layout_vx_frameSize)
        self.file_content.addWidget(self.field_vxHeader_quantizer)
        self.file_content.addItem(self.layout_vx_seekTable)

        self.dropdown_model_entry = QtWidgets.QComboBox(self.page_explorer)
        self.dropdown_model_entry.currentIndexChanged.connect(lambda: self.treeCall())
        self.dropdown_model_geometry = QtWidgets.QComboBox(self.page_explorer)
        self.dropdown_model_geometry.currentIndexChanged.connect(lambda: self.treeCall())
        self.file_content_model = lib.widget.View3D(self.page_explorer)
        self.file_content.addWidget(self.dropdown_model_entry)
        self.file_content.addWidget(self.dropdown_model_geometry)
        self.file_content.addWidget(self.file_content_model)

        # File callers
        self.FILEOPEN_WIDGETS: list[QtWidgets.QWidget] = [self.tree, *self.viewFormatsGroup.actions(), self.displayConvAction]

        # Level Editor(WIP)
        self.level_editpannel = QtWidgets.QWidget(self.page_leveleditor)
        self.level_editpannel.setSizePolicy(QtWidgets.QSizePolicy.Policy.Maximum, QtWidgets.QSizePolicy.Policy.Preferred)
        self.level_editpannel.setLayout(QtWidgets.QVBoxLayout())
        self.level_editpannel.layout().setContentsMargins(0,0,0,0)
        self.level_editpannel.layout().setSpacing(0)

        self.layout_level_save = QtWidgets.QGridLayout()

        self.button_level_save = QtWidgets.QPushButton("Save level", self.level_editpannel)
        self.button_level_save.setMaximumWidth(75)
        self.button_level_save.setToolTip("Save this level's changes")
        self.button_level_save.pressed.connect(self.save_level)
        self.button_level_save.setDisabled(True)

        self.button_level_export = QtWidgets.QPushButton("Export level data...", self.level_editpannel)
        self.button_level_export.setToolTip("Export level tiles as images")
        self.button_level_export.pressed.connect(self.exportLevelCall)
        self.button_level_export.setDisabled(True)

        self.button_level_load = QtWidgets.QPushButton("Load level", self.level_editpannel)
        self.button_level_load.setMaximumWidth(75)
        self.button_level_load.setToolTip("Load tileset(s) and layout. May take some time")
        self.button_level_load.pressed.connect(self.loadLevel)
        self.button_level_load.setDisabled(True)

        self.layout_level_save.addWidget(self.button_level_save, 0, 0)
        self.layout_level_save.addWidget(self.button_level_load, 0, 1)
        self.layout_level_save.addWidget(self.button_level_export, 1, 0, 1, 2)

        self.field_level_subarea_id = lib.widget.BetterSpinBox(self.level_editpannel)
        self.field_level_subarea_id.isInt = True
        self.field_level_subarea_id.setRange(0, 0xFFFF)
        self.field_level_subarea_id.setToolTip("The ID of this level's area")
        self.field_level_subarea_id.valueChanged.connect(lambda: self.button_level_save.setEnabled(True))
        self.field_level_subarea_id.setDisabled(True)

        self.dropdown_level_area = QtWidgets.QComboBox(self.level_editpannel)
        self.dropdown_level_area.setPlaceholderText("Select...")
        self.dropdown_level_area.setToolTip("Choose an overlay to load")
        self.dropdown_level_area.currentIndexChanged.connect(self.updateLevelareaUI)
        self.dropdown_level_area.setDisabled(True)

        self.lineedit_level_tilesetName = QtWidgets.QLineEdit("N/A", self.level_editpannel)
        self.lineedit_level_tilesetName.setToolTip("The name of the asset file that is used")
        self.lineedit_level_tilesetName.setMaxLength(8)
        self.lineedit_level_tilesetName.setMaximumWidth(self.lineedit_level_tilesetName.fontMetrics().boundingRectChar("m").width()*self.lineedit_level_tilesetName.maxLength())
        self.lineedit_level_tilesetName.textChanged.connect(lambda: self.button_level_save.setEnabled(True))
        self.lineedit_level_tilesetName.setDisabled(True)

        self.layout_level_type = QtWidgets.QVBoxLayout()
        self.layout_level_type.setAlignment(QtCore.Qt.AlignmentFlag.AlignTop)
        self.layout_level_type.setContentsMargins(0,24,0,0)
        self.dropdown_level_type = QtWidgets.QComboBox(self.level_editpannel)
        self.dropdown_level_type.setPlaceholderText("N/A")
        self.dropdown_level_type.setMaximumWidth(100)
        self.dropdown_level_type.setToolTip("Choose between normal level and scanner map (if applicable)")
        self.dropdown_level_type.currentIndexChanged.connect(lambda: self.group_radar_tilesetType.setEnabled(self.dropdown_level_type.currentIndex() == 1))
        self.dropdown_level_type.currentIndexChanged.connect(lambda: self.checkbox_level_layout0.setEnabled(self.dropdown_level_type.currentIndex() == 0))
        self.dropdown_level_type.currentIndexChanged.connect(lambda: self.checkbox_level_layout1.setEnabled(self.dropdown_level_type.currentIndex() == 0))
        self.dropdown_level_type.currentIndexChanged.connect(lambda: self.checkbox_level_layout2.setEnabled(self.dropdown_level_type.currentIndex() == 0))
        self.dropdown_level_type.currentIndexChanged.connect(lambda: self.checkbox_level_layout3.setEnabled(self.dropdown_level_type.currentIndex() == 0))
        self.dropdown_level_type.setDisabled(True)

        self.layout_level_layouts = QtWidgets.QHBoxLayout()
        self.checkbox_level_layout0 = QtWidgets.QCheckBox("0", self.level_editpannel)
        self.checkbox_level_layout0.setToolTip("Load Layout 0")
        self.checkbox_level_layout0.setChecked(True)
        self.checkbox_level_layout0.setDisabled(True)
        self.checkbox_level_layout1 = QtWidgets.QCheckBox("1", self.level_editpannel)
        self.checkbox_level_layout1.setToolTip("Load Layout 1")
        self.checkbox_level_layout1.setDisabled(True)
        self.checkbox_level_layout2 = QtWidgets.QCheckBox("2", self.level_editpannel)
        self.checkbox_level_layout2.setToolTip("Load Layout 2")
        self.checkbox_level_layout2.setDisabled(True)
        self.checkbox_level_layout3 = QtWidgets.QCheckBox("3", self.level_editpannel)
        self.checkbox_level_layout3.setToolTip("Load Layout 3")
        self.checkbox_level_layout3.setDisabled(True)
        self.layout_level_layouts.addWidget(self.checkbox_level_layout0)
        self.layout_level_layouts.addWidget(self.checkbox_level_layout1)
        self.layout_level_layouts.addWidget(self.checkbox_level_layout2)
        self.layout_level_layouts.addWidget(self.checkbox_level_layout3)

        self.layout_level_type.addWidget(self.dropdown_level_type)
        self.layout_level_type.addItem(self.layout_level_layouts)

        self.radio_radar_LX = QtWidgets.QRadioButton(self.level_editpannel)
        self.radio_radar_LX.setText("Model LX")
        self.radio_radar_PX = QtWidgets.QRadioButton(self.level_editpannel)
        self.radio_radar_PX.setText("Model PX")
        self.buttonGroup_radar_tilesetType = QtWidgets.QButtonGroup()
        self.buttonGroup_radar_tilesetType.addButton(self.radio_radar_LX, 2) # rindex to getData
        self.buttonGroup_radar_tilesetType.addButton(self.radio_radar_PX, 1)
        #self.buttonGroup_radar_tilesetType.idReleased.connect(self.loadLevel)
        self.group_radar_tilesetType = QtWidgets.QGroupBox(self.level_editpannel)
        self.group_radar_tilesetType.setSizePolicy(QtWidgets.QSizePolicy.Policy.Maximum, QtWidgets.QSizePolicy.Policy.Maximum)
        self.group_radar_tilesetType.setTitle("Radar mode")
        self.group_radar_tilesetType.setLayout(QtWidgets.QVBoxLayout())
        self.group_radar_tilesetType.layout().setSpacing(0)
        self.group_radar_tilesetType.layout().addWidget(self.radio_radar_LX)
        self.group_radar_tilesetType.layout().addWidget(self.radio_radar_PX)
        self.group_radar_tilesetType.setDisabled(True)

        self.tabs_level = QtWidgets.QTabWidget(self.level_editpannel)
        self.tabs_level.setContentsMargins(0,0,0,0)
        self.page_level_tileset = QtWidgets.QWidget(self.tabs_level)
        self.page_level_tileset.setLayout(QtWidgets.QVBoxLayout())
        self.page_level_tileset.layout().setSpacing(0)
        self.page_level_tileset.layout().setContentsMargins(10,0,0,0)
        self.page_level_screens = QtWidgets.QWidget(self.tabs_level)
        self.page_level_screens.setLayout(QtWidgets.QVBoxLayout())
        self.page_level_screens.layout().setContentsMargins(0,0,0,0)
        self.page_level_entities = QtWidgets.QWidget(self.tabs_level)
        self.page_level_entities.setLayout(QtWidgets.QVBoxLayout())
        self.page_level_entities.layout().setContentsMargins(10,0,0,0)
        self.page_level_routines = QtWidgets.QWidget(self.tabs_level)
        self.page_level_routines.setLayout(QtWidgets.QVBoxLayout())
        self.page_level_routines.layout().setContentsMargins(10,0,0,0)
        self.page_level_view = QtWidgets.QWidget(self.tabs_level)
        self.page_level_view.setLayout(QtWidgets.QVBoxLayout())
        self.page_level_view.layout().setContentsMargins(10,0,0,0)

        self.tabs_level.addTab(self.page_level_tileset, "Tileset")
        self.tabs_level.addTab(self.page_level_screens, "Screen Layouts")
        self.tabs_level.addTab(self.page_level_entities, "Entities")
        self.tabs_level.addTab(self.page_level_routines, "Subroutines")
        self.tabs_level.addTab(self.page_level_view, "View")

        self.dropdown_metaTile_collisionShape = QtWidgets.QComboBox(self.page_level_tileset)
        self.dropdown_metaTile_collisionShape.setToolTip("Choose collision geometry to apply")
        self.dropdown_metaTile_collisionShape.addItems(["0 - Air",
                                                        "1 - Solid",
                                                        "2 - lower 2x1 slope /",
                                                        "3 - upper 2x1 slope /",
                                                        "4 - lower 4x1 slope /",
                                                        "5 - lower middle 4x1 slope /",
                                                        "6 - upper middle 4x1 slope /",
                                                        "7 - upper 4x1 slope /",
                                                        "8 - upper 2x1 slope \\",
                                                        "9 - lower 2x1 slope \\",
                                                        "A - upper 4x1 slope \\",
                                                        "B - upper middle 4x1 slope \\",
                                                        "C - lower middle 4x1 slope \\",
                                                        "D - lower 4x1 slope \\",
                                                        "E - ladder end",
                                                        "F - ladder"])
        self.dropdown_metaTile_collisionShape.currentIndexChanged.connect(self.changeTileShape)
        self.dropdown_metaTile_collisionShape.setDisabled(True)

        self.group_metaTile_gfx = QtWidgets.QGroupBox(self.page_level_tileset)
        self.group_metaTile_gfx.setSizePolicy(QtWidgets.QSizePolicy.Policy.Maximum, QtWidgets.QSizePolicy.Policy.Maximum)
        self.group_metaTile_gfx.setTitle("Meta Tile Graphics")
        self.group_metaTile_gfx.setLayout(QtWidgets.QGridLayout())
        self.group_metaTile_gfx.layout().setAlignment(QtCore.Qt.AlignmentFlag.AlignCenter)
        self.group_metaTile_gfx.layout().setSpacing(0)
        self.group_metaTile_gfx.setDisabled(True)

        self.field_metaTile_topLeft_id = lib.widget.BetterSpinBox(self.page_level_tileset)
        self.field_metaTile_topLeft_id.setToolTip("Tile ID")
        self.field_metaTile_topLeft_id.isInt = True
        self.field_metaTile_topLeft_id.set_numfill(3)
        self.field_metaTile_topLeft_id.setRange(0x0000, 0xFFFF)
        self.field_metaTile_topLeft_id.valueChanged.connect(lambda: self.changeTileGfx(0, 0xFFFF-0x03FF, self.field_metaTile_topLeft_id.value()))
        self.checkbox_metaTile_topLeft_flipH = QtWidgets.QCheckBox(self.page_level_tileset)
        self.checkbox_metaTile_topLeft_flipH.setText("H")
        self.checkbox_metaTile_topLeft_flipH.checkStateChanged.connect(lambda: self.changeTileGfx(0, 0xFFFF-0x0400, self.checkbox_metaTile_topLeft_flipH.isChecked()))
        self.field_metaTile_topLeft_attr = lib.widget.BetterSpinBox(self.page_level_tileset)
        self.field_metaTile_topLeft_attr.setToolTip("Palette ID")
        self.field_metaTile_topLeft_attr.isInt = True
        self.field_metaTile_topLeft_attr.setRange(0x0000, 0xFFFF)
        self.field_metaTile_topLeft_attr.valueChanged.connect(lambda: self.changeTileGfx(0, 0xFFFF-0xF000, self.field_metaTile_topLeft_attr.value()))
        self.checkbox_metaTile_topLeft_flipV = QtWidgets.QCheckBox(self.page_level_tileset)
        self.checkbox_metaTile_topLeft_flipV.setText("V")
        self.checkbox_metaTile_topLeft_flipV.checkStateChanged.connect(lambda: self.changeTileGfx(0, 0xFFFF-0x0800, self.checkbox_metaTile_topLeft_flipV.isChecked()))

        self.field_metaTile_topRight_id = lib.widget.BetterSpinBox(self.page_level_tileset)
        self.field_metaTile_topRight_id.setToolTip("Tile ID")
        self.field_metaTile_topRight_id.isInt = True
        self.field_metaTile_topRight_id.set_numfill(3)
        self.field_metaTile_topRight_id.setRange(0x0000, 0xFFFF)
        self.field_metaTile_topRight_id.valueChanged.connect(lambda: self.changeTileGfx(1, 0xFFFF-0x03FF, self.field_metaTile_topRight_id.value()))
        self.checkbox_metaTile_topRight_flipH = QtWidgets.QCheckBox(self.page_level_tileset)
        self.checkbox_metaTile_topRight_flipH.setText("H")
        self.checkbox_metaTile_topRight_flipH.checkStateChanged.connect(lambda: self.changeTileGfx(1, 0xFFFF-0x0400, self.checkbox_metaTile_topRight_flipH.isChecked()))
        self.field_metaTile_topRight_attr = lib.widget.BetterSpinBox(self.page_level_tileset)
        self.field_metaTile_topRight_attr.setToolTip("Palette ID")
        self.field_metaTile_topRight_attr.isInt = True
        self.field_metaTile_topRight_attr.setRange(0x0000, 0xFFFF)
        self.field_metaTile_topRight_attr.valueChanged.connect(lambda: self.changeTileGfx(1, 0xFFFF-0xF000, self.field_metaTile_topRight_attr.value()))
        self.checkbox_metaTile_topRight_flipV = QtWidgets.QCheckBox(self.page_level_tileset)
        self.checkbox_metaTile_topRight_flipV.setText("V")
        self.checkbox_metaTile_topRight_flipV.checkStateChanged.connect(lambda: self.changeTileGfx(1, 0xFFFF-0x0800, self.checkbox_metaTile_topRight_flipV.isChecked()))

        self.field_metaTile_bottomLeft_id = lib.widget.BetterSpinBox(self.page_level_tileset)
        self.field_metaTile_bottomLeft_id.setToolTip("Tile ID")
        self.field_metaTile_bottomLeft_id.isInt = True
        self.field_metaTile_bottomLeft_id.set_numfill(3)
        self.field_metaTile_bottomLeft_id.setRange(0x0000, 0xFFFF)
        self.field_metaTile_bottomLeft_id.valueChanged.connect(lambda: self.changeTileGfx(2, 0xFFFF-0x03FF, self.field_metaTile_bottomLeft_id.value()))
        self.checkbox_metaTile_bottomLeft_flipH = QtWidgets.QCheckBox(self.page_level_tileset)
        self.checkbox_metaTile_bottomLeft_flipH.setText("H")
        self.checkbox_metaTile_bottomLeft_flipH.checkStateChanged.connect(lambda: self.changeTileGfx(2, 0xFFFF-0x0400, self.checkbox_metaTile_bottomLeft_flipH.isChecked()))
        self.field_metaTile_bottomLeft_attr = lib.widget.BetterSpinBox(self.page_level_tileset)
        self.field_metaTile_bottomLeft_attr.setToolTip("Palette ID")
        self.field_metaTile_bottomLeft_attr.isInt = True
        self.field_metaTile_bottomLeft_attr.setRange(0x0000, 0xFFFF)
        self.field_metaTile_bottomLeft_attr.valueChanged.connect(lambda: self.changeTileGfx(2, 0xFFFF-0xF000, self.field_metaTile_bottomLeft_attr.value()))
        self.checkbox_metaTile_bottomLeft_flipV = QtWidgets.QCheckBox(self.page_level_tileset)
        self.checkbox_metaTile_bottomLeft_flipV.setText("V")
        self.checkbox_metaTile_bottomLeft_flipV.checkStateChanged.connect(lambda: self.changeTileGfx(2, 0xFFFF-0x0800, self.checkbox_metaTile_bottomLeft_flipV.isChecked()))

        self.field_metaTile_bottomRight_id = lib.widget.BetterSpinBox(self.page_level_tileset)
        self.field_metaTile_bottomRight_id.setToolTip("Tile ID")
        self.field_metaTile_bottomRight_id.isInt = True
        self.field_metaTile_bottomRight_id.set_numfill(3)
        self.field_metaTile_bottomRight_id.setRange(0x0000, 0xFFFF)
        self.field_metaTile_bottomRight_id.valueChanged.connect(lambda: self.changeTileGfx(3, 0xFFFF-0x03FF, self.field_metaTile_bottomRight_id.value()))
        self.checkbox_metaTile_bottomRight_flipH = QtWidgets.QCheckBox(self.page_level_tileset)
        self.checkbox_metaTile_bottomRight_flipH.setText("H")
        self.checkbox_metaTile_bottomRight_flipH.checkStateChanged.connect(lambda: self.changeTileGfx(3, 0xFFFF-0x0400, self.checkbox_metaTile_bottomRight_flipH.isChecked()))
        self.field_metaTile_bottomRight_attr = lib.widget.BetterSpinBox(self.page_level_tileset)
        self.field_metaTile_bottomRight_attr.setToolTip("Palette ID")
        self.field_metaTile_bottomRight_attr.isInt = True
        self.field_metaTile_bottomRight_attr.setRange(0x0000, 0xFFFF)
        self.field_metaTile_bottomRight_attr.valueChanged.connect(lambda: self.changeTileGfx(3, 0xFFFF-0xF000, self.field_metaTile_bottomRight_attr.value()))
        self.checkbox_metaTile_bottomRight_flipV = QtWidgets.QCheckBox(self.page_level_tileset)
        self.checkbox_metaTile_bottomRight_flipV.setText("V")
        self.checkbox_metaTile_bottomRight_flipV.checkStateChanged.connect(lambda: self.changeTileGfx(3, 0xFFFF-0x0800, self.checkbox_metaTile_bottomRight_flipV.isChecked()))

        self.group_metaTile_gfx.layout().addWidget(self.field_metaTile_topLeft_id, 0, 0)
        self.group_metaTile_gfx.layout().addWidget(self.checkbox_metaTile_topLeft_flipH, 0, 1)
        self.group_metaTile_gfx.layout().addWidget(self.field_metaTile_topLeft_attr, 1, 0)
        self.group_metaTile_gfx.layout().addWidget(self.checkbox_metaTile_topLeft_flipV, 1, 1)
        self.group_metaTile_gfx.layout().addWidget(self.field_metaTile_topRight_id, 0, 2)
        self.group_metaTile_gfx.layout().addWidget(self.checkbox_metaTile_topRight_flipH, 0, 3)
        self.group_metaTile_gfx.layout().addWidget(self.field_metaTile_topRight_attr, 1, 2)
        self.group_metaTile_gfx.layout().addWidget(self.checkbox_metaTile_topRight_flipV, 1, 3)
        self.group_metaTile_gfx.layout().addWidget(QtWidgets.QLabel(), 2, 0, 1, 3)
        self.group_metaTile_gfx.layout().addWidget(self.field_metaTile_bottomLeft_id, 3, 0)
        self.group_metaTile_gfx.layout().addWidget(self.checkbox_metaTile_bottomLeft_flipH, 3, 1)
        self.group_metaTile_gfx.layout().addWidget(self.field_metaTile_bottomLeft_attr, 4, 0)
        self.group_metaTile_gfx.layout().addWidget(self.checkbox_metaTile_bottomLeft_flipV, 4, 1)
        self.group_metaTile_gfx.layout().addWidget(self.field_metaTile_bottomRight_id, 3, 2)
        self.group_metaTile_gfx.layout().addWidget(self.checkbox_metaTile_bottomRight_flipH, 3, 3)
        self.group_metaTile_gfx.layout().addWidget(self.field_metaTile_bottomRight_attr, 4, 2)
        self.group_metaTile_gfx.layout().addWidget(self.checkbox_metaTile_bottomRight_flipV, 4, 3)

        self.checkbox_metaTile_attrRospark = QtWidgets.QCheckBox(self.page_level_tileset)
        self.checkbox_metaTile_attrRospark.setText("Rospark pole")
        self.checkbox_metaTile_attrRospark.setStatusTip("This attribute is only used in ZXA.")
        self.checkbox_metaTile_attrRospark.checkStateChanged.connect(lambda: self.changeTileShapeAttr(0, self.checkbox_metaTile_attrRospark.isChecked()))
        self.checkbox_metaTile_attrRospark.setDisabled(True)
        self.checkbox_metaTile_attrWaterfall = QtWidgets.QCheckBox(self.page_level_tileset)
        self.checkbox_metaTile_attrWaterfall.setText("Waterfall")
        self.checkbox_metaTile_attrWaterfall.setStatusTip("This attribute is only used in ZXA. Will act as air, but Model L can still swim in it.")
        self.checkbox_metaTile_attrWaterfall.checkStateChanged.connect(lambda: self.changeTileShapeAttr(1, self.checkbox_metaTile_attrWaterfall.isChecked()))
        self.checkbox_metaTile_attrWaterfall.setDisabled(True)
        self.checkbox_metaTile_attrUnk2 = QtWidgets.QCheckBox(self.page_level_tileset)
        self.checkbox_metaTile_attrUnk2.setText("Unused?")
        self.checkbox_metaTile_attrUnk2.checkStateChanged.connect(lambda: self.changeTileShapeAttr(2, self.checkbox_metaTile_attrUnk2.isChecked()))
        self.checkbox_metaTile_attrUnk2.setDisabled(True)
        self.checkbox_metaTile_attrMetal = QtWidgets.QCheckBox(self.page_level_tileset)
        self.checkbox_metaTile_attrMetal.setText("Metallic sound")
        self.checkbox_metaTile_attrMetal.checkStateChanged.connect(lambda: self.changeTileShapeAttr(3, self.checkbox_metaTile_attrMetal.isChecked()))
        self.checkbox_metaTile_attrMetal.setDisabled(True)

        self.checkbox_metaTile_attrSpike = QtWidgets.QCheckBox(self.page_level_tileset)
        self.checkbox_metaTile_attrSpike.setText("Spike")
        self.checkbox_metaTile_attrSpike.checkStateChanged.connect(lambda: self.changeTileAttr("11111110", self.checkbox_metaTile_attrSpike.isChecked()))
        self.checkbox_metaTile_attrSpike.setDisabled(True)
        self.checkbox_metaTile_attrWater = QtWidgets.QCheckBox(self.page_level_tileset)
        self.checkbox_metaTile_attrWater.setText("Underwater")
        self.checkbox_metaTile_attrWater.checkStateChanged.connect(lambda: self.changeTileAttr("11111101", self.checkbox_metaTile_attrWater.isChecked()))
        self.checkbox_metaTile_attrWater.setDisabled(True)
        self.checkbox_metaTile_attrNoCeilHang = QtWidgets.QCheckBox(self.page_level_tileset)
        self.checkbox_metaTile_attrNoCeilHang.setText("No ceiling hang")
        self.checkbox_metaTile_attrNoCeilHang.checkStateChanged.connect(lambda: self.changeTileAttr("11111011", self.checkbox_metaTile_attrNoCeilHang.isChecked()))
        self.checkbox_metaTile_attrNoCeilHang.setDisabled(True)
        self.checkbox_metaTile_attrNoWalljump = QtWidgets.QCheckBox(self.page_level_tileset)
        self.checkbox_metaTile_attrNoWalljump.setText("No walljump")
        self.checkbox_metaTile_attrNoWalljump.checkStateChanged.connect(lambda: self.changeTileAttr("11110111", self.checkbox_metaTile_attrNoWalljump.isChecked()))
        self.checkbox_metaTile_attrNoWalljump.setDisabled(True)
        self.checkbox_metaTile_attrSand = QtWidgets.QCheckBox(self.page_level_tileset)
        self.checkbox_metaTile_attrSand.setText("Quicksand")
        self.checkbox_metaTile_attrSand.checkStateChanged.connect(lambda: self.changeTileAttr("11101111", self.checkbox_metaTile_attrSand.isChecked()))
        self.checkbox_metaTile_attrSand.setDisabled(True)
        self.radio_metaTile_attrNone = QtWidgets.QRadioButton(self.page_level_tileset)
        self.radio_metaTile_attrNone.setText("Normal")
        self.radio_metaTile_attrConveyR = QtWidgets.QRadioButton(self.page_level_tileset)
        self.radio_metaTile_attrConveyR.setText("Conveyor >>")
        self.radio_metaTile_attrConveyR.setStatusTip("For unknown reasons, this attribute only works on levels that already have conveyor belts.")
        self.radio_metaTile_attrConveyL = QtWidgets.QRadioButton(self.page_level_tileset)
        self.radio_metaTile_attrConveyL.setText("Conveyor <<")
        self.radio_metaTile_attrConveyL.setStatusTip("For unknown reasons, this attribute only works on levels that already have conveyor belts.")
        self.radio_metaTile_attrIce = QtWidgets.QRadioButton(self.page_level_tileset)
        self.radio_metaTile_attrIce.setText("Ice")
        self.buttonGroup_metaTile_attrConvey = QtWidgets.QButtonGroup(self.page_level_tileset)
        self.buttonGroup_metaTile_attrConvey.addButton(self.radio_metaTile_attrNone, 0)
        self.buttonGroup_metaTile_attrConvey.addButton(self.radio_metaTile_attrConveyR, 1)
        self.buttonGroup_metaTile_attrConvey.addButton(self.radio_metaTile_attrConveyL, 2)
        self.buttonGroup_metaTile_attrConvey.addButton(self.radio_metaTile_attrIce, 3)
        self.buttonGroup_metaTile_attrConvey.idReleased.connect(lambda: self.changeTileAttr("10011111", self.buttonGroup_metaTile_attrConvey.checkedId()))
        self.layout_metaTile_attrConvey = QtWidgets.QGridLayout()
        self.group_metaTile_attrConvey = QtWidgets.QGroupBox(self.page_level_tileset)
        self.group_metaTile_attrConvey.setSizePolicy(QtWidgets.QSizePolicy.Policy.Maximum, QtWidgets.QSizePolicy.Policy.Minimum)
        self.group_metaTile_attrConvey.setTitle("Floor type")
        self.group_metaTile_attrConvey.setLayout(QtWidgets.QVBoxLayout())
        self.group_metaTile_attrConvey.layout().addWidget(self.radio_metaTile_attrNone)
        self.group_metaTile_attrConvey.layout().addWidget(self.radio_metaTile_attrConveyR)
        self.group_metaTile_attrConvey.layout().addWidget(self.radio_metaTile_attrConveyL)
        self.group_metaTile_attrConvey.layout().addWidget(self.radio_metaTile_attrIce)
        self.group_metaTile_attrConvey.setDisabled(True)
        self.layout_metaTile_attrConvey.addWidget(self.group_metaTile_attrConvey)
        self.checkbox_metaTile_attrPlat = QtWidgets.QCheckBox(self.page_level_tileset)
        self.checkbox_metaTile_attrPlat.setText("Platform")
        self.checkbox_metaTile_attrPlat.setStatusTip("Has only top collision and allows to drop through it with Down+Jump. Model P can hang from it and climb it.")
        self.checkbox_metaTile_attrPlat.checkStateChanged.connect(lambda: self.changeTileAttr("01111111", self.checkbox_metaTile_attrPlat.isChecked()))
        self.checkbox_metaTile_attrPlat.setDisabled(True)

        self.layout_metaTile_shape = QtWidgets.QVBoxLayout()
        self.layout_metaTile_shape.addWidget(self.dropdown_metaTile_collisionShape)
        self.layout_metaTile_shape.addWidget(self.group_metaTile_gfx)

        self.layout_metaTile_attr = QtWidgets.QVBoxLayout()
        self.layout_metaTile_attr.setSpacing(0)
        self.layout_metaTile_attr.setContentsMargins(0, 0, 0, 0)
        self.layout_metaTile_attr.addWidget(self.checkbox_metaTile_attrRospark)
        self.layout_metaTile_attr.addWidget(self.checkbox_metaTile_attrWaterfall)
        self.layout_metaTile_attr.addWidget(self.checkbox_metaTile_attrUnk2)
        self.layout_metaTile_attr.addWidget(self.checkbox_metaTile_attrMetal)
        self.layout_metaTile_attr.addWidget(self.checkbox_metaTile_attrSpike)
        self.layout_metaTile_attr.addWidget(self.checkbox_metaTile_attrWater)
        self.layout_metaTile_attr.addWidget(self.checkbox_metaTile_attrNoCeilHang)
        self.layout_metaTile_attr.addWidget(self.checkbox_metaTile_attrNoWalljump)
        self.layout_metaTile_attr.addWidget(self.checkbox_metaTile_attrSand)
        self.layout_metaTile_attr.addWidget(self.checkbox_metaTile_attrPlat)

        self.layout_level_areaName = QtWidgets.QVBoxLayout()
        self.layout_level_areaName.setAlignment(QtCore.Qt.AlignmentFlag.AlignVCenter)
        self.layout_level_areaName.setContentsMargins(0,0,0,0)
        self.layout_level_areaName.addWidget(self.field_level_subarea_id)
        self.layout_level_areaName.addWidget(self.dropdown_level_area)
        self.layout_level_areaName.addWidget(self.lineedit_level_tilesetName)

        self.layout_level_area = QtWidgets.QHBoxLayout()
        self.layout_level_area.addItem(self.layout_level_save)
        self.layout_level_area.addItem(self.layout_level_areaName)
        self.layout_level_area.addItem(self.layout_level_type)
        self.layout_level_area.addWidget(self.group_radar_tilesetType)

        self.layout_metaTile_properties = QtWidgets.QHBoxLayout()
        self.layout_metaTile_properties.setSpacing(10)
        self.layout_metaTile_properties.addItem(self.layout_metaTile_shape)
        self.layout_metaTile_properties.addItem(self.layout_metaTile_attr)
        self.layout_metaTile_properties.addItem(self.layout_metaTile_attrConvey)
        self.tabs_level_tileset = QtWidgets.QTabWidget(self.page_level_tileset)
        self.tabs_level_tileset.setContentsMargins(0,0,0,0)

        self.checkbox_tileset_loadAll = QtWidgets.QCheckBox("Load all tilesets", self.page_level_tileset)
        self.checkbox_tileset_loadAll.setStatusTip("Whether or not all used tilesets should be loaded. Disable if you want levels to load faster and don't need to see the graphics.")
        self.checkbox_tileset_loadAll.setChecked(True)
        self.checkbox_tileset_loadAll.hide()

        #Screens
        self.tabs_level_screens = QtWidgets.QTabWidget(self.page_level_screens)
        self.page_level_screens_layout0 = QtWidgets.QScrollArea(self.tabs_level_screens)
        self.page_level_screens_layout0.setObjectName("0")
        self.page_level_screens_layout1 = QtWidgets.QScrollArea(self.tabs_level_screens)
        self.page_level_screens_layout1.setObjectName("1")
        self.page_level_screens_layout2 = QtWidgets.QScrollArea(self.tabs_level_screens)
        self.page_level_screens_layout2.setObjectName("2")
        self.page_level_screens_layout3 = QtWidgets.QScrollArea(self.tabs_level_screens)
        self.page_level_screens_layout3.setObjectName("3")
        self.page_level_screens_layout_camera = QtWidgets.QScrollArea(self.tabs_level_screens)
        self.page_level_screens_layout_camera.setStatusTip("0=Free range; 2-D=Sticky if delta>2; E=Sky; F=Killzone")
        self.page_level_screens_layout_radar = QtWidgets.QScrollArea(self.tabs_level_screens)
        self.page_level_screens_map_offset = QtWidgets.QScrollArea(self.tabs_level_screens)
        self.page_level_screens_map_behavior = QtWidgets.QScrollArea(self.tabs_level_screens)
        self.tabs_level_screens.addTab(self.page_level_screens_layout0, "0")
        self.tabs_level_screens.addTab(self.page_level_screens_layout1, "1")
        self.tabs_level_screens.addTab(self.page_level_screens_layout2, "2")
        self.tabs_level_screens.addTab(self.page_level_screens_layout3, "3")
        self.tabs_level_screens.addTab(self.page_level_screens_layout_camera, "Camera Scroll")
        self.tabs_level_screens.addTab(self.page_level_screens_layout_radar, "Radar Scope")
        self.tabs_level_screens.addTab(self.page_level_screens_map_offset, "Tileset Offset Map")
        self.tabs_level_screens.addTab(self.page_level_screens_map_behavior, "Behavior Map")
        for tab_i in range(self.tabs_level_screens.count()):
            tab: QtWidgets.QScrollArea = self.tabs_level_screens.widget(tab_i)
            tab.setWidgetResizable(True)
            tab.setWidget(QtWidgets.QWidget())
            tab.widget().setLayout(QtWidgets.QGridLayout())
            tab.widget().layout().setSpacing(0)
            tab.widget().layout().setContentsMargins(0,0,0,0)

        #Entities
        self.checkbox_entities_enable = QtWidgets.QCheckBox(self.page_level_entities)
        self.checkbox_entities_enable.setChecked(True)
        self.checkbox_entities_enable.setText("Load Entities")
        self.checkbox_entities_gfxEnable = QtWidgets.QCheckBox(self.page_level_entities)
        self.checkbox_entities_gfxEnable.setChecked(True)
        self.checkbox_entities_gfxEnable.setText("Load Entity Graphics")
        self.layout_entitySettings = QtWidgets.QHBoxLayout()
        self.layout_entitySettings.addWidget(self.checkbox_entities_enable)
        self.layout_entitySettings.addWidget(self.checkbox_entities_gfxEnable)

        self.tabs_level_entities = QtWidgets.QTabWidget(self.page_level_entities)
        self.page_level_entities_coords = QtWidgets.QWidget(self.tabs_level_entities)
        self.page_level_entities_coords.setLayout(QtWidgets.QGridLayout())
        self.label_level_entities_coords_id = QtWidgets.QLabel("Entity Index: ", self.page_level_entities_coords)
        self.label_level_entities_coords_id.setMaximumHeight(50)
        self.field_level_entities_coords_x = lib.widget.LabeledSpinBox(self.page_level_entities_coords, labelText="X:", Vertical=True, isInt=True)
        self.field_level_entities_coords_x.setDisabled(True)
        self.field_level_entities_coords_x.setRange(0, 0xFFFFFF)
        self.field_level_entities_coords_x.setToolTip("X")
        self.field_level_entities_coords_x.valueChanged.connect(lambda: self.button_level_save.setEnabled(True))
        self.field_level_entities_coords_x.valueChanged.connect(lambda: self.changeEntityAttribute(self.levelEdited_ovl_object.entities.coords.entityList,
                                                                self.gfx_view_level.scene().selectedItems()[0].coordIndex if
                                                                len(self.gfx_view_level.scene().selectedItems()) and isinstance(self.gfx_view_level.scene().selectedItems()[0], lib.widget.LevelEntityItem) else None,
                                                                "x",
                                                                self.field_level_entities_coords_x.value()))
        self.field_level_entities_coords_x.valueChanged.connect(lambda: self.gfx_view_level.scene().selectedItems()[0].setX(self.gfx_view_level.getSceneX(self.field_level_entities_coords_x.value())) if
                                                                not self.field_level_entities_coords_x.sb.isValueChangedAuto and len(self.gfx_view_level.scene().selectedItems()) and isinstance(self.gfx_view_level.scene().selectedItems()[0], lib.widget.LevelEntityItem) else None)
        self.field_level_entities_coords_y = lib.widget.LabeledSpinBox(self.page_level_entities_coords, labelText="Y:", Vertical=True, isInt=True)
        self.field_level_entities_coords_y.setDisabled(True)
        self.field_level_entities_coords_y.setRange(0, 0xFFFF)
        self.field_level_entities_coords_y.setToolTip("Y")
        self.field_level_entities_coords_y.valueChanged.connect(lambda: self.button_level_save.setEnabled(True))
        self.field_level_entities_coords_y.valueChanged.connect(lambda: self.changeEntityAttribute(self.levelEdited_ovl_object.entities.coords.entityList,
                                                                self.gfx_view_level.scene().selectedItems()[0].coordIndex if
                                                                len(self.gfx_view_level.scene().selectedItems()) and isinstance(self.gfx_view_level.scene().selectedItems()[0], lib.widget.LevelEntityItem) else None,
                                                                "y",
                                                                self.field_level_entities_coords_y.value()))
        self.field_level_entities_coords_y.valueChanged.connect(lambda: self.gfx_view_level.scene().selectedItems()[0].setY(self.gfx_view_level.getSceneY(self.field_level_entities_coords_y.value())) if
                                                                not self.field_level_entities_coords_y.sb.isValueChangedAuto and len(self.gfx_view_level.scene().selectedItems()) and isinstance(self.gfx_view_level.scene().selectedItems()[0], lib.widget.LevelEntityItem) else None)
        self.field_level_entities_coords_slot = lib.widget.LabeledSpinBox(self.page_level_entities_coords, labelText="Slot:", Vertical=True, isInt=True)
        self.field_level_entities_coords_slot.setDisabled(True)
        self.field_level_entities_coords_slot.setRange(0, 0xFFFF)
        self.field_level_entities_coords_slot.setToolTip("Slot ID")
        self.field_level_entities_coords_slot.valueChanged.connect(lambda: self.button_level_save.setEnabled(True))
        self.field_level_entities_coords_slot.valueChanged.connect(lambda: self.changeEntityAttribute(self.levelEdited_ovl_object.entities.coords.entityList,
                                                                self.gfx_view_level.scene().selectedItems()[0].coordIndex if
                                                                len(self.gfx_view_level.scene().selectedItems()) and isinstance(self.gfx_view_level.scene().selectedItems()[0], lib.widget.LevelEntityItem) else None,
                                                                "slot",
                                                                self.field_level_entities_coords_slot.value()))
        self.field_level_entities_coords_slot.valueChanged.connect(lambda: self.loadEntityProperties())
        self.page_level_entities_coords.layout().addWidget(self.label_level_entities_coords_id, 0, 0, 1, 2)
        self.page_level_entities_coords.layout().addWidget(self.field_level_entities_coords_x, 1, 0)
        self.page_level_entities_coords.layout().addWidget(self.field_level_entities_coords_y, 1, 1)
        self.page_level_entities_coords.layout().addWidget(self.field_level_entities_coords_slot, 2, 0, 1, 2)
        self.page_level_entities_slots = QtWidgets.QWidget(self.tabs_level_entities)
        self.page_level_entities_slots.setLayout(QtWidgets.QGridLayout())
        self.label_level_entities_slots_id = QtWidgets.QLabel("Slot Index: ", self.page_level_entities_slots)
        self.label_level_entities_slots_id.setMaximumHeight(50)
        self.field_level_entities_slots_attr = lib.widget.LabeledSpinBox(self.page_level_entities_slots, labelText="Flags:", Vertical=True, isInt=True)
        self.field_level_entities_slots_attr.setDisabled(True)
        self.field_level_entities_slots_attr.setRange(0, 0xFF)
        self.field_level_entities_slots_attr.setToolTip("Flags")
        self.field_level_entities_slots_attr.valueChanged.connect(lambda: self.button_level_save.setEnabled(True))
        self.field_level_entities_slots_attr.valueChanged.connect(lambda: self.changeEntityAttribute(self.levelEdited_ovl_object.entities.slots.entityList,
                                                                self.field_level_entities_coords_slot.value(),
                                                                "flag",
                                                                self.field_level_entities_slots_attr.value()))
        self.field_level_entities_slots_kind = lib.widget.LabeledSpinBox(self.page_level_entities_slots, labelText="Kind:", Vertical=True, isInt=True)
        self.field_level_entities_slots_kind.setDisabled(True)
        self.field_level_entities_slots_kind.setRange(0, 0xFF)
        self.field_level_entities_slots_kind.setToolTip("Kind")
        self.field_level_entities_slots_kind.valueChanged.connect(lambda: self.button_level_save.setEnabled(True))
        self.field_level_entities_slots_kind.valueChanged.connect(lambda: self.changeEntityAttribute(self.levelEdited_ovl_object.entities.slots.entityList,
                                                                self.field_level_entities_coords_slot.value(),
                                                                "kind",
                                                                self.field_level_entities_slots_kind.value()))
        self.field_level_entities_slots_subkind = lib.widget.LabeledSpinBox(self.page_level_entities_slots, labelText="Sub-kind:", Vertical=True, isInt=True)
        self.field_level_entities_slots_subkind.setDisabled(True)
        self.field_level_entities_slots_subkind.setRange(0, 0xFF)
        self.field_level_entities_slots_subkind.setToolTip("Sub kind")
        self.field_level_entities_slots_subkind.valueChanged.connect(lambda: self.button_level_save.setEnabled(True))
        self.field_level_entities_slots_subkind.valueChanged.connect(lambda: self.changeEntityAttribute(self.levelEdited_ovl_object.entities.slots.entityList,
                                                                self.field_level_entities_coords_slot.value(),
                                                                "subkind",
                                                                self.field_level_entities_slots_subkind.value()))
        self.field_level_entities_slots_role = lib.widget.LabeledSpinBox(self.page_level_entities_slots, labelText="Role:", Vertical=True, isInt=True)
        self.field_level_entities_slots_role.setDisabled(True)
        self.field_level_entities_slots_role.setRange(0, 0xFF)
        self.field_level_entities_slots_role.setToolTip("Role")
        self.field_level_entities_slots_role.valueChanged.connect(lambda: self.button_level_save.setEnabled(True))
        self.field_level_entities_slots_role.valueChanged.connect(lambda: self.changeEntityAttribute(self.levelEdited_ovl_object.entities.slots.entityList,
                                                                self.field_level_entities_coords_slot.value(),
                                                                "role",
                                                                self.field_level_entities_slots_role.value()))
        self.field_level_entities_slots_modifier = lib.widget.LabeledSpinBox(self.page_level_entities_slots, labelText="Modifier:", Vertical=True, isInt=True)
        self.field_level_entities_slots_modifier.setDisabled(True)
        self.field_level_entities_slots_modifier.setRange(0, 0xFF)
        self.field_level_entities_slots_modifier.setToolTip("Modifier")
        self.field_level_entities_slots_modifier.valueChanged.connect(lambda: self.button_level_save.setEnabled(True))
        self.field_level_entities_slots_modifier.valueChanged.connect(lambda: self.changeEntityAttribute(self.levelEdited_ovl_object.entities.slots.entityList,
                                                                self.field_level_entities_coords_slot.value(),
                                                                "modifier",
                                                                self.field_level_entities_slots_modifier.value()))
        self.field_level_entities_slots_unk5 = lib.widget.LabeledSpinBox(self.page_level_entities_slots, labelText="Unknown(0x5):", Vertical=True, isInt=True)
        self.field_level_entities_slots_unk5.setDisabled(True)
        self.field_level_entities_slots_unk5.setRange(0, 0xFF)
        self.field_level_entities_slots_unk5.setToolTip("5")
        self.field_level_entities_slots_unk5.valueChanged.connect(lambda: self.button_level_save.setEnabled(True))
        self.field_level_entities_slots_unk5.valueChanged.connect(lambda: self.changeEntityAttribute(self.levelEdited_ovl_object.entities.slots.entityList,
                                                                self.field_level_entities_coords_slot.value(),
                                                                "unk5",
                                                                self.field_level_entities_slots_unk5.value()))
        self.field_level_entities_slots_unk6 = lib.widget.LabeledSpinBox(self.page_level_entities_slots, labelText="Unknown(0x6):", Vertical=True, isInt=True)
        self.field_level_entities_slots_unk6.setDisabled(True)
        self.field_level_entities_slots_unk6.setRange(0, 0xFF)
        self.field_level_entities_slots_unk6.setToolTip("6")
        self.field_level_entities_slots_unk6.valueChanged.connect(lambda: self.button_level_save.setEnabled(True))
        self.field_level_entities_slots_unk6.valueChanged.connect(lambda: self.changeEntityAttribute(self.levelEdited_ovl_object.entities.slots.entityList,
                                                                self.field_level_entities_coords_slot.value(),
                                                                "unk6",
                                                                self.field_level_entities_slots_unk6.value()))
        self.field_level_entities_slots_unk7 = lib.widget.LabeledSpinBox(self.page_level_entities_slots, labelText="Unknown(0x7):", Vertical=True, isInt=True)
        self.field_level_entities_slots_unk7.setDisabled(True)
        self.field_level_entities_slots_unk7.setRange(0, 0xFF)
        self.field_level_entities_slots_unk7.setToolTip("7")
        self.field_level_entities_slots_unk7.valueChanged.connect(lambda: self.button_level_save.setEnabled(True))
        self.field_level_entities_slots_unk7.valueChanged.connect(lambda: self.changeEntityAttribute(self.levelEdited_ovl_object.entities.slots.entityList,
                                                                self.field_level_entities_coords_slot.value(),
                                                                "unk7",
                                                                self.field_level_entities_slots_unk7.value()))
        self.field_level_entities_slots_unk8 = lib.widget.LabeledSpinBox(self.page_level_entities_slots, labelText="Unknown(0x8):", Vertical=True, isInt=True)
        self.field_level_entities_slots_unk8.setDisabled(True)
        self.field_level_entities_slots_unk8.setRange(0, 0xFF)
        self.field_level_entities_slots_unk8.setToolTip("8")
        self.field_level_entities_slots_unk8.valueChanged.connect(lambda: self.button_level_save.setEnabled(True))
        self.field_level_entities_slots_unk8.valueChanged.connect(lambda: self.changeEntityAttribute(self.levelEdited_ovl_object.entities.slots.entityList,
                                                                self.field_level_entities_coords_slot.value(),
                                                                "unk8",
                                                                self.field_level_entities_slots_unk8.value()))
        self.field_level_entities_slots_unk9 = lib.widget.LabeledSpinBox(self.page_level_entities_slots, labelText="Unknown(0x9):", Vertical=True, isInt=True)
        self.field_level_entities_slots_unk9.setDisabled(True)
        self.field_level_entities_slots_unk9.setRange(0, 0xFF)
        self.field_level_entities_slots_unk9.setToolTip("9")
        self.field_level_entities_slots_unk9.valueChanged.connect(lambda: self.button_level_save.setEnabled(True))
        self.field_level_entities_slots_unk9.valueChanged.connect(lambda: self.changeEntityAttribute(self.levelEdited_ovl_object.entities.slots.entityList,
                                                                self.field_level_entities_coords_slot.value(),
                                                                "unk9",
                                                                self.field_level_entities_slots_unk9.value()))
        self.field_level_entities_slots_unkA = lib.widget.LabeledSpinBox(self.page_level_entities_slots, labelText="Unknown(0xA):", Vertical=True, isInt=True)
        self.field_level_entities_slots_unkA.setDisabled(True)
        self.field_level_entities_slots_unkA.setRange(0, 0xFF)
        self.field_level_entities_slots_unkA.setToolTip("A")
        self.field_level_entities_slots_unkA.valueChanged.connect(lambda: self.button_level_save.setEnabled(True))
        self.field_level_entities_slots_unkA.valueChanged.connect(lambda: self.changeEntityAttribute(self.levelEdited_ovl_object.entities.slots.entityList,
                                                                self.field_level_entities_coords_slot.value(),
                                                                "unkA",
                                                                self.field_level_entities_slots_unkA.value()))
        self.field_level_entities_slots_unkB = lib.widget.LabeledSpinBox(self.page_level_entities_slots, labelText="Unknown(0xB):", Vertical=True, isInt=True)
        self.field_level_entities_slots_unkB.setDisabled(True)
        self.field_level_entities_slots_unkB.setRange(0, 0xFF)
        self.field_level_entities_slots_unkB.setToolTip("B")
        self.field_level_entities_slots_unkB.valueChanged.connect(lambda: self.button_level_save.setEnabled(True))
        self.field_level_entities_slots_unkB.valueChanged.connect(lambda: self.changeEntityAttribute(self.levelEdited_ovl_object.entities.slots.entityList,
                                                                self.field_level_entities_coords_slot.value(),
                                                                "unkB",
                                                                self.field_level_entities_slots_unkB.value()))
        self.page_level_entities_slots.layout().addWidget(self.label_level_entities_slots_id, 0, 0, 1, 2)
        self.page_level_entities_slots.layout().addWidget(self.field_level_entities_slots_attr, 1, 0)
        self.page_level_entities_slots.layout().addWidget(self.field_level_entities_slots_kind, 2, 0)
        self.page_level_entities_slots.layout().addWidget(self.field_level_entities_slots_subkind, 3, 0)
        self.page_level_entities_slots.layout().addWidget(self.field_level_entities_slots_role, 4, 0)
        self.page_level_entities_slots.layout().addWidget(self.field_level_entities_slots_modifier, 5, 0)
        self.page_level_entities_slots.layout().addWidget(self.field_level_entities_slots_unk5, 1, 1)
        self.page_level_entities_slots.layout().addWidget(self.field_level_entities_slots_unk6, 2, 1)
        self.page_level_entities_slots.layout().addWidget(self.field_level_entities_slots_unk7, 3, 1)
        self.page_level_entities_slots.layout().addWidget(self.field_level_entities_slots_unk8, 4, 1)
        self.page_level_entities_slots.layout().addWidget(self.field_level_entities_slots_unk9, 5, 1)
        self.page_level_entities_slots.layout().addWidget(self.field_level_entities_slots_unkA, 6, 1)
        self.page_level_entities_slots.layout().addWidget(self.field_level_entities_slots_unkB, 7, 1)
        self.page_level_entities_preload = QtWidgets.QWidget(self.tabs_level_entities)
        self.page_level_entities_preload.setLayout(QtWidgets.QGridLayout())
        self.tabs_level_entities.addTab(self.page_level_entities_coords, "Coordinates")
        self.tabs_level_entities.addTab(self.page_level_entities_slots, "Slot data")
        self.tabs_level_entities.addTab(self.page_level_entities_preload, "Preload data")

        #View parameters

        self.checkbox_level_fitInView = QtWidgets.QCheckBox("Reset view", self.page_level_view)
        self.checkbox_level_fitInView.setChecked(True)
        # todo: add option to choose on what layer graphics are drawn
        self.group_view_focus = QtWidgets.QGroupBox(self.page_level_view)
        self.group_view_focus.setLayout(QtWidgets.QVBoxLayout())
        self.buttonGroup_view_focus = QtWidgets.QButtonGroup(self.page_level_view)
        self.group_view_focus.setTitle("Layout Focus")
        self.radio_view_focusAny = QtWidgets.QRadioButton(self.page_level_view)
        self.radio_view_focusAny.setText("Any layout")
        self.radio_view_focusAny.setChecked(True)
        self.radio_view_focus0 = QtWidgets.QRadioButton(self.page_level_view)
        self.radio_view_focus0.setText("Layout 0")
        self.radio_view_focus1 = QtWidgets.QRadioButton(self.page_level_view)
        self.radio_view_focus1.setText("Layout 1")
        self.radio_view_focus2 = QtWidgets.QRadioButton(self.page_level_view)
        self.radio_view_focus2.setText("Layout 2")
        self.radio_view_focus3 = QtWidgets.QRadioButton(self.page_level_view)
        self.radio_view_focus3.setText("Layout 3")
        self.buttonGroup_view_focus.addButton(self.radio_view_focusAny) # id will be automatically assigned a negative value besides -1
        self.buttonGroup_view_focus.addButton(self.radio_view_focus0, 0)
        self.buttonGroup_view_focus.addButton(self.radio_view_focus1, 1)
        self.buttonGroup_view_focus.addButton(self.radio_view_focus2, 2)
        self.buttonGroup_view_focus.addButton(self.radio_view_focus3, 3)
        self.buttonGroup_view_focus.idToggled.connect(self.setScreenLayoutInteractible)
        self.group_view_focus.layout().addWidget(self.radio_view_focusAny)
        self.group_view_focus.layout().addWidget(self.radio_view_focus0)
        self.group_view_focus.layout().addWidget(self.radio_view_focus1)
        self.group_view_focus.layout().addWidget(self.radio_view_focus2)
        self.group_view_focus.layout().addWidget(self.radio_view_focus3)
        # todo: add option to hide or show any loaded layout
        self.group_view_hide = QtWidgets.QGroupBox(self.page_level_view)
        self.group_view_hide.setLayout(QtWidgets.QVBoxLayout())
        self.group_view_hide.setTitle("Show Layouts")

        self.page_level_view.layout().addWidget(self.checkbox_level_fitInView)
        self.page_level_view.layout().addWidget(self.group_view_focus)
        self.page_level_view.layout().addWidget(self.group_view_hide)


        self.gfx_view_level = lib.widget.LevelView(self.page_leveleditor, screenSpacing=4)
        self.gfx_view_level.scene().selectionChanged.connect(self.loadEntityProperties)

        self.page_leveleditor.layout().addWidget(self.level_editpannel)
        self.level_editpannel.layout().addItem(self.layout_level_area)
        self.level_editpannel.layout().addWidget(self.tabs_level)
        self.page_level_tileset.layout().addWidget(self.checkbox_tileset_loadAll)
        self.page_level_tileset.layout().addItem(self.layout_metaTile_properties)
        self.page_level_tileset.layout().addWidget(self.tabs_level_tileset)
        self.page_level_screens.layout().addWidget(self.tabs_level_screens)
        self.page_level_entities.layout().addItem(self.layout_entitySettings)
        self.page_level_entities.layout().addWidget(self.tabs_level_entities)
        self.page_leveleditor.layout().addWidget(self.gfx_view_level)

        # Tweaks(WIP)
        self.tabs_tweaks = QtWidgets.QTabWidget(self.page_tweaks)

        self.button_tweak_save = QtWidgets.QPushButton("Apply Tweaks", self.page_tweaks)
        self.button_tweak_save.pressed.connect(self.save_tweaks)
        self.button_tweak_save.setDisabled(True)
        self.dropdown_tweak_target = QtWidgets.QComboBox(self.page_tweaks)
        self.dropdown_tweak_target.setToolTip("Choose a target to appy tweaks to")
        self.dropdown_tweak_target.currentTextChanged.connect(self.tweakTargetCall)
        self.dropdown_tweak_target.hide()
        self.page_tweaks.layout().addWidget(self.button_tweak_save)
        self.page_tweaks.layout().addWidget(self.dropdown_tweak_target)
        self.page_tweaks.layout().addWidget(self.tabs_tweaks)

        self.page_tweaks_stats = QtWidgets.QWidget(self.tabs_tweaks)
        self.page_tweaks_stats.setLayout(QtWidgets.QGridLayout())

        self.page_tweaks_physics = QtWidgets.QWidget(self.tabs_tweaks)
        self.page_tweaks_physics.setLayout(QtWidgets.QGridLayout())

        self.page_tweaks_behaviour = QtWidgets.QWidget(self.tabs_tweaks)
        self.page_tweaks_behaviour.setLayout(QtWidgets.QGridLayout())

        self.page_tweaks_misc = QtWidgets.QWidget(self.tabs_tweaks)
        self.page_tweaks_misc.setLayout(QtWidgets.QGridLayout())

        self.tabs_tweaks.addTab(self.page_tweaks_stats, "Stats")


        self.tabs_tweaks.addTab(self.page_tweaks_physics, "Physics")


        self.tabs_tweaks.addTab(self.page_tweaks_behaviour, "Behaviour")


        self.tabs_tweaks.addTab(self.page_tweaks_misc, "Misc.")


        # Patches
        self.button_patches_apply = QtWidgets.QPushButton("Apply Patches", self.page_patches)
        self.button_patches_apply.pressed.connect(self.patch_game)
        self.button_patches_apply.setDisabled(True)
        self.tree_patches = lib.widget.EditorTree(self.page_patches)
        self.tree_patches.setColumnCount(4)
        self.tree_patches.setHeaderLabels(["Enabled", "Address", "Name", "Type", "Size"])
        self.tree_patches.header().resizeSection(2, 250)
        self.tree_patches.itemChanged.connect(self.patch_checkboxUpdate)
        self.tree_patches.itemChanged.connect(lambda: self.button_patches_apply.setEnabled(True))
        self.tree_patches_checkboxes = [] # stores the state of checkboxes for complex checkbox logic

        self.page_patches.layout().addWidget(self.button_patches_apply)
        self.page_patches.layout().addWidget(self.tree_patches)
        # Shortcuts
        #QtWidgets.QKeySequenceEdit()

        self.setStatusBar(QtWidgets.QStatusBar(self))


    def progressShow(self):
        self.window_progress.move(self.pos().x() + (self.width() - self.window_progress.width())//2, self.pos().y() + self.height()//2) # center progress bar
        self.progress.setValue(0)
        self.label_progress.setText("")
        self.window_progress.show()

    def progressUpdate(self, percent: int, status: str="", isgame: bool=None, title: str=None, pixmap: QtGui.QPixmap=None):
        self.progress.setValue(percent)
        self.label_progress.setText(status)
        if isgame == True:
            self.label_progress_title.show()
            self.label_progress_icon.show()
        elif isgame == False:
            self.label_progress_title.hide()
            self.label_progress_icon.hide()
        if title:
            self.label_progress_title.setText(title)
        if pixmap:
            self.label_progress_icon.setPixmap(pixmap)
        app.processEvents()

    def progressHide(self):
        self.progress.setValue(0)
        self.label_progress.setText("")
        self.window_progress.close()

    """
    def runTasks(self, runnableInfo_list: list[list[QtCore.QRunnable, list[QtCore.Q_ARG], QtCore.pyqtSignal, lambda _: _]]):
        pool = QtCore.QThreadPool.globalInstance()
        for runnableInfo in runnableInfo_list:
            # 2. Instantiate the subclass of QRunnable
            runnable_inst = runnableInfo[0](*runnableInfo[1])
            app.processEvents()
            getattr(runnable_inst.signals, runnableInfo[2]).connect(runnableInfo[3])
            # 3. Call start()
            pool.start(runnable_inst)
            self.setWindowTitle(self.windowTitle() + " (Running " + str(pool.activeThreadCount()) + " Threads)")

    def clearTasks(self):
        pool = QtCore.QThreadPool.globalInstance()
        pool.clear()
        self.setWindowTitle(self.windowTitle().split(" (Running ")[0])
    """

    def file_fromItem(self, item: QtWidgets.QTreeWidgetItem):
        tree = item.treeWidget()
        name = ""
        data = bytes()
        objs = [self.rom.files]
        if tree == self.tree:
            name = item.text(1) + "." + item.text(2)
            data = objs[0][int(item.text(0))]
        else:
            if tree.ContextNameType == "[Filenames]":
                name = item.text(1) + ("." + item.text(2)).replace(".Folder", " and contents")
            else:
                name = tree.ContextNameType + item.text(0)
            if tree == self.tree_arm9: # 02000000 - 00004000 = 01FFC000
                objs[0] = self.rom.arm9
                if item.text(1) == "main code file":
                    data = self.rom.arm9
                else:
                    if item.text(2) == "True":
                        try: # convert dynamically according to base (also arm9 window should update on base change)
                            item_next = tree.itemBelow(item)
                            data = self.rom.arm9[lib.datconv.strToNum(item.text(0), self.displayBase) - 0x01FFC000 - 0x00004000:lib.datconv.strToNum(item.text(0), self.displayBase) - 0x01FFC000 - 0x00004000 + (lib.datconv.strToNum(item_next.text(0), self.displayBase) - lib.datconv.strToNum(item.text(0), self.displayBase))]
                        except Exception:
                            data = self.rom.arm9[lib.datconv.strToNum(item.text(0), self.displayBase) - 0x01FFC000 - 0x00004000:]
                    else:
                        print("Explicit ARM9 code-sections are not (yet) supported")
                        return None
                        #data = ndspy.codeCompression._compress(self.rom.loadArm9().sections[int(tree.indexFromItem(item).row())].data) #compressed
                name += ".bin"
            if tree == self.tree_arm7: # 02380000 - 0014E000 = 02232000
                self.rom.arm7EntryAddress
                objs[0] = self.rom.arm7
                if item.text(2) == "True":
                    try:
                        item_next = tree.itemBelow(item)
                        data = self.rom.arm7[
                            lib.datconv.strToNum(item.text(0), self.displayBase) - 0x02232000 - 0x0014E000
                            :lib.datconv.strToNum(item.text(0), self.displayBase) - 0x02232000 - 0x0014E000 + (lib.datconv.strToNum(item_next.text(0), self.displayBase) - lib.datconv.strToNum(item.text(0), self.displayBase))]
                    except Exception:
                        data = self.rom.arm7[lib.datconv.strToNum(item.text(0), self.displayBase) - 0x02232000 - 0x0014E000]
                else:
                    print("Explicit ARM7 code-sections are not (yet) supported")
                    return None
                    #ndspy.codeCompression.compress(self.rom.loadArm7().sections[int(tree.indexFromItem(item).row())].data)
                name += ".bin"
            if tree == self.tree_arm9Ovltable:
                data = self.rom.files[int(item.text(0))] #self.rom.arm9OverlayTable
                name += ".bin"
            if tree == self.tree_arm7Ovltable:
                data = self.rom.files[int(item.text(0))] #.loadArm7Overlays()[int(item.text(0))].data
                name += ".bin"
            if tree in self.trees_sdat:
                objs.append(self.sdats[self.dropdown_sdat.currentIndex()])
                data_list = [
                objs[1].sequences,
                objs[1].sequenceArchives,
                objs[1].banks,
                objs[1].waveArchives,
                objs[1].sequencePlayers,
                objs[1].streams,
                objs[1].streamPlayers,
                objs[1].groups
                ]
                objs.append(None) # category
                objs.append(None) # file
                # to ensure that the loop is correctly exited once the results are found
                file_found = False
                for category in data_list:
                    if file_found: break
                    for file in category:
                        if file_found: break
                        objs[3] = file[1]
                        objs[2] = category
                        if file[0] == item.text(1):
                            try:
                                data = objs[3].save()
                                if isinstance(data, tuple):
                                    data = data[0]
                            except ValueError:
                                data = None
                            file_found = True
                        elif item.parent() != None and file[0] == item.parent().text(1):
                            if item.text(2) == "SWAV":
                                objs.append(objs[3].waves[int(item.text(0))])
                                data = objs[4].save()
                            elif item.text(2) == "SSARS":
                                objs.append(objs[3].sequences[int(item.text(0))][1])
                                data = objs[4].save()
                                print(data)
                                if isinstance(data, tuple):
                                    data = data[0]
                                if not objs[4].parsed and data is not None:
                                    data = int.to_bytes(data, 1+data//0x100, 'little')
                            elif item.text(2) == "Instrument":
                                objs.append(objs[3].instruments[int(item.text(0))])
                                if objs[4] is not None:
                                    data = objs[4].save()
                                else:
                                    data = None
                            else:
                                print(f"unhandled data type: {item.text(2)}")
                                data = None
                            file_found = True
                if file_found == False:
                    print(f"no matches found for {item.text(1)}")
                    return None
        return FileInfo(data, name, objs)
    
    def patches_reload(self):
        #print("call")
        self.tree_patches.blockSignals(True)
        #self.progress.show()
        self.tree_patches.clear()
        self.tree_patches_checkboxes.clear()
        if self.isGameSupported:
            patches = []
            for patch in self.gamedat.patches:
                #self.progress.setValue(self.progress.value()+12)
                #QtWidgets.QTreeWidgetItem(None, ["", "<address>", "<patch name>", "<patch type>", "<size>"])
                if isinstance(patch[2], tuple): # if patch contains patches
                    patch_item = QtWidgets.QTreeWidgetItem(None, ["", "N/A", patch[0], patch[1], "0"])
                    patches.append(patch_item)
                    patch_size = 0
                    subPatchMatches = 0
                    for subPatch in patch:
                        if isinstance(subPatch, tuple):
                            subPatch_item = QtWidgets.QTreeWidgetItem(patch_item, ["", str(lib.datconv.numToStr(subPatch[0], self.displayBase, self.displayAlphanumeric).zfill(8)), subPatch[1], "Patch Segment", str(lib.datconv.numToStr(len(subPatch[3].replace("-", ""))//2, self.displayBase, self.displayAlphanumeric).zfill(1))])
                            subPatch_item.setToolTip(0, subPatch[3])
                            subPatch_item.setFlags(patch_item.flags() | QtCore.Qt.ItemFlag.ItemIsUserCheckable)
                            patch_item.addChild(subPatch_item)
                            patch_size += len(subPatch[3].replace("-", ""))
                            patchType = patch_item.text(3)
                            if patchType == "arm9":
                                data_ref = self.arm9_decompressed.save()[subPatch[0]:subPatch[0]+len(subPatch[3])//2]
                            else:
                                data_ref = self.rom.save()[subPatch[0]:subPatch[0]+len(subPatch[3])//2]
                            if data_ref.hex().upper() == subPatch[3]:
                                subPatchMatches += 1
                                subPatch_item.setCheckState(0, QtCore.Qt.CheckState.Checked)
                            else:
                                subPatch_item.setCheckState(0, QtCore.Qt.CheckState.Unchecked)
                            self.tree_patches_checkboxes.append(subPatch_item.checkState(0))
                    patch_item.setText(4, f"{lib.datconv.numToStr(patch_size//2, self.displayBase, self.displayAlphanumeric).zfill(1)}")
                    patch_item.setFlags(patch_item.flags() | QtCore.Qt.ItemFlag.ItemIsUserCheckable)
                    if subPatchMatches == patch_item.childCount(): # Check for already applied patches
                        patch_item.setCheckState(0, QtCore.Qt.CheckState.Checked)
                    elif subPatchMatches > 0:
                        patch_item.setCheckState(0, QtCore.Qt.CheckState.PartiallyChecked)
                    else:
                        patch_item.setCheckState(0, QtCore.Qt.CheckState.Unchecked)
                    self.tree_patches_checkboxes.append(patch_item.checkState(0))
                else: # if patch contains no subpatches
                    patch_item = QtWidgets.QTreeWidgetItem(None, ["", str(lib.datconv.numToStr(patch[0], self.displayBase, self.displayAlphanumeric).zfill(8)), patch[1], patch[2], str(lib.datconv.numToStr(len(patch[4].replace("-", ""))//2, self.displayBase, self.displayAlphanumeric).zfill(1))])
                    patch_item.setToolTip(0, str(patch[4]))
                    patches.append(patch_item)
                    patch_item.setFlags(patch_item.flags() | QtCore.Qt.ItemFlag.ItemIsUserCheckable)
                    patchType = patch_item.text(3)
                    if patchType == "arm9":
                        data_ref = self.arm9_decompressed.save()[patch[0]:patch[0]+len(patch[4])//2]
                    else:
                        data_ref = self.rom.save()[patch[0]:patch[0]+len(patch[4])//2]
                    if data_ref.hex().upper() == patch[4]: # Check for already applied patches
                        patch_item.setCheckState(0, QtCore.Qt.CheckState.Checked)
                    else:
                        patch_item.setCheckState(0, QtCore.Qt.CheckState.Unchecked)
                    self.tree_patches_checkboxes.append(patch_item.checkState(0))
            self.tree_patches.addTopLevelItems(patches)
        self.tree_patches.blockSignals(False)
        #self.progress.setValue(100)
        #self.progress.close()

    def openCall(self):
        filename = QtWidgets.QFileDialog.getOpenFileName(
            self,
            "Open File",
            PATH_ROOT,
            "NDS Files (*.nds *.srl);; All Files (*)",
            options=QtWidgets.QFileDialog.Option.DontUseNativeDialog,
        )
        if not filename == ("", ""):
            self.loadROM(filename[0])

    def loadFat(self): # ndspy already does this to load the ROM properly, but does not store any of the info on the fat in the final rom object
        self.rom_fat.clear()
        rom = self.rom.save()
        fat_offset = int.from_bytes(rom[0x48:0x4C], "little") # read from nds header
        fat_size = int.from_bytes(rom[0x4C:0x50], "little")
        for i in range(fat_size//8): # 8 bytes for start and end address of each file, so this is like range(fileCount)
            self.rom_fat.append(int.from_bytes(rom[fat_offset+i*8:fat_offset+i*8+4], "little"))

    def handleROMFail(self, exception: str):
        self.progressHide()
        print(exception)
        QtWidgets.QMessageBox.critical(
        self,
        "Failed to load ROM",
        str(exception)
        )
        self.setWindowTitle("Mega Man ZX Editor")
        self.setWindowIcon(QtGui.QIcon(PATH_ROOT + 'icons/appicon'))
        for widget in self.findChildren(QtWidgets.QWidget):
            widget.blockSignals(False)

    def loadROM(self, fname: str):
        if fname == "" or not os.path.exists(fname):
            self.handleROMFail("Could not find the file to load. Make sure the path entered is valid.")
            return
        if len(open(fname, 'rb').read()) <= 0:
            self.handleROMFail("An empty file is not a valid ROM! Please select a valid Nintendo DS file.")
            return

        # reset stuff to prevent conflicts
        self.rom = None
        self.sdats = []
        self.disable_editing_ui()

        self.progressShow() # progress bar
        self.progressUpdate(0, "Loading ROM", False) # icon and title won't show until loaded
        #self.runTasks([[RunnableDisplayProgress, [], "valueChanged", self.progress.setValue]])
        pathSep = "/"
        if not "/" in fname:
            pathSep = "\\"
        nameParts = fname.split(pathSep)[len(fname.split(pathSep)) - 1].rsplit(".", 1)
        self.romToEdit_path = fname
        self.romToEdit_name = nameParts[0]
        self.romToEdit_ext = "." + nameParts[-1]
        self.setWindowTitle("Mega Man ZX Editor" + " \"" + self.romToEdit_name + self.romToEdit_ext + "\"")
        try:
            self.rom = ndspy.rom.NintendoDSRom.fromFile(fname)
            self.treeUpdate()
            # create a file allocation table that can be read rapidly because ndspy does not provide any
            self.loadFat()
            offset_icon_image = 0x20
            offset_icon_pal = offset_icon_image + 0x200
            offset_icon_title = offset_icon_pal + 0x20
            icon_pixmap = QtGui.QPixmap.fromImage(lib.datconv.binToQt(
                bytearray(self.rom.iconBanner[offset_icon_image:offset_icon_pal]),
                lib.datconv.BGR15_to_ARGB32(self.rom.iconBanner[offset_icon_pal:offset_icon_title]),
                lib.datconv.CompressionAlgorithmEnum.FOURBPP,
                4, 4
                ))
            icon_title = str(self.rom.iconBanner[offset_icon_title:offset_icon_title+0x100].decode('UTF-16LE').replace("\x00", ""))
            print(icon_title)
        except Exception as e:
            self.handleROMFail(e)
            return
        try:
            #fileID = str(self.rom.filenames).rpartition(".sdat")[0].split()[-2]
            for i, item in enumerate(self.tree.findItems("sdat", QtCore.Qt.MatchFlag.MatchRecursive, column=2)):
                try:
                    fileID = int(item.text(0))
                    sdat = ndspy.soundArchive.SDAT(self.rom.files[fileID])
                    sdat.fileID = fileID
                    self.sdats.append(sdat)
                    print(f"SDAT at {fileID}")
                except Exception:
                    print(f"Failed to load SDAT at {fileID}")
                    continue
            #self.sdats[self.dropdown_sdat.currentIndex()].fatLengthsIncludePadding = True
            self.action_sdat.setEnabled(True)
        except Exception as e:
            print(e)
            self.window_progress.hide()
            self.sdats = []
            dialog = QtWidgets.QMessageBox(self)
            dialog.setWindowTitle("No SDAT")
            dialog.setWindowIcon(QtGui.QIcon(PATH_ROOT + 'icons/exclamation'))
            dialog.setText("Sound data archive was not found. \n This means that sound data may not be there or may not be in a recognizable format.")
            dialog.exec()
            self.progressShow()
        self.progressUpdate(10, "Obtaining metadata")
        self.temp_path = PATH_ROOT + "temp/" + (self.romToEdit_name+self.romToEdit_ext)
        try:
            rom_name = self.rom.name.decode()
        except UnicodeDecodeError as e:
            self.handleROMFail("ROM name invalid:\n"+str(e))
            return
        self.setWindowTitle("Mega Man ZX Editor" + " <" + rom_name + ", Serial ID " + ''.join(char for char in self.rom.idCode.decode("utf-8") if char.isalnum())  + ", Rev." + str(self.rom.version) + ", Region " + str(self.rom.region) + ">" + " \"" + self.romToEdit_name + self.romToEdit_ext + "\"")
        if not rom_name in lib.gamedat.GameEnum.__members__:
            print("ROM is NOT supported! Continue at your own risk!")
            self.isGameSupported = False
            self.window_progress.hide()
            dialog = QtWidgets.QMessageBox(self)
            dialog.setWindowTitle("Warning!")
            dialog.setWindowIcon(QtGui.QIcon(PATH_ROOT + 'icons/exclamation'))
            dialog.setText("Game \"" + rom_name + "\" is NOT supported! Continue at your own risk!")
            dialog.exec()
            self.window_progress.show()
        else:
            self.isGameSupported = True

        self.gamedat = lib.gamedat.GameEnum[rom_name if self.isGameSupported else "UNSUPPORTED"]

        self.progressUpdate(20, "Loading ARM9", True, icon_title, icon_pixmap)
        self.arm9_decompressed = self.rom.loadArm9()
        if len(self.arm9_decompressed.sections[0].data) == 0:
            self.handleROMFail("The ARM9 is missing!")
            return
        self.treeArm9Update()
        self.progressUpdate(30, "Loading ARM7")
        self.treeArm7Update()
        self.progressUpdate(40, "Loading SDAT")
        self.treeSdatUpdate()
        #print(self.rom.filenames)
        self.progressUpdate(45, "Loading Tweaks")
        self.loadTweaks()
        self.progressUpdate(50, "Loading Patches")
        self.patches_reload()
        self.progressUpdate(90, "Loading game-specific content")
        self.dropdown_dialogueNames.clear()
        if self.arm9_decompressed.codeSettingsOffs is not None:
            arm9_data = self.arm9_decompressed.save() # this crashes if codeSettingsOffs is None
            arm9_dialogueAddr = self.gamedat.arm9Addrs["dialogue names jp"]
            for i in range(0x100):
                arm9_dialogueName = arm9_data[arm9_dialogueAddr+i*0x0C:arm9_dialogueAddr+i*0x0C+0x0C]
                if not 0xFF in arm9_dialogueName:
                    break
                self.dropdown_dialogueNames.addItem(f"Name 0x{i:02X}")
            self.dropdown_dialogueNames.setCurrentIndex(-1)
        self.progressUpdate(100, "Finishing load")
        self.enable_editing_ui()
        self.file_content_text.setDisabled(True)
        self.progressHide()
        

    def enable_editing_ui(self):
        #self.button_codeedit.setDisabled(False)
        self.importSubmenu.setDisabled(False)
        self.button_file_save.show()
        self.action_save.setDisabled(False)
        self.saveAction.setDisabled(False)
        self.action_arm9.setDisabled(False)
        self.action_arm7.setDisabled(False)
        self.button_playtest.setDisabled(False)
        for i in range(self.tree.columnCount()):
            self.tree.showColumn(i)
        if self.gamedat.name.endswith("ZX"):
            self.dropdown_tweak_target.addItems(["Player", "Player(Hu)", "Player(X)", "Player(ZX)", "Player(HX)", "Player(LX)", "Player(FX)", "Player(PX)", "Player(OX)", "Other"])
        self.dropdown_tweak_target.setCurrentIndex(-1)
        self.dropdown_tweak_target.show()
        self.button_tweak_save.setDisabled(False)
        self.field_address.show()
        self.label_file_size.show()
        self.dropdown_level_area.blockSignals(True)
        if self.tree_arm9Ovltable.topLevelItemCount(): # assume that level overlays are strictly those loaded at the highest RAM address
            self.dropdown_level_area.addItems([item.text(0) for item in self.tree_arm9Ovltable.findItems(self.tree_arm9Ovltable.topLevelItem(self.tree_arm9Ovltable.topLevelItemCount()-1).text(1), QtCore.Qt.MatchFlag.MatchExactly, 1)])
            self.loadOvelrayStructAddressTable()
        self.dropdown_level_area.setCurrentIndex(-1)
        self.dropdown_level_area.setEnabled(True)
        for i in range(self.layout_level_area.count()):
            widget = self.layout_level_area.itemAt(i).widget()
            if not widget in [None, self.button_level_save, self.dropdown_level_type]:
                widget.setEnabled(True)
        self.button_level_load.setEnabled(True)
        for widget in self.findChildren(QtWidgets.QWidget):
            widget.blockSignals(False)

    def disable_editing_ui(self):
        self.tree.setCurrentItem(None)
        self.field_address.setRange(0,0) # set address to 0 for consistency with the fact that no file is selected
        self.tree_patches.clear()
        #self.button_codeedit.setDisabled(False)
        self.importSubmenu.setDisabled(True)
        self.button_file_save.hide()
        self.action_save.setDisabled(True)
        self.action_arm9.setDisabled(True)
        self.action_arm7.setDisabled(True)
        self.button_playtest.setDisabled(True)
        for i in range(self.tree.columnCount()):
            self.tree.hideColumn(i)
        self.dropdown_tweak_target.hide()
        self.dropdown_tweak_target.clear()
        self.button_tweak_save.setDisabled(True)
        self.field_address.hide()
        self.label_file_size.hide()
        self.field_level_subarea_id.setDisabled(True)
        self.lineedit_level_tilesetName.setDisabled(True)
        self.lineedit_level_tilesetName.setText("N/A")
        self.dropdown_level_area.setEnabled(False)
        for i in range(self.layout_level_area.count()):
            widget = self.layout_level_area.itemAt(i).widget()
            if widget != None:
                widget.setEnabled(False)
        self.button_level_save.setEnabled(False)
        self.button_level_load.setEnabled(False)
        self.button_level_export.setEnabled(False)
        self.unloadTilesets()
        for widget in self.findChildren(QtWidgets.QWidget):
            widget.blockSignals(True)
        self.gfx_view_level.scene().clear()
        self.dropdown_level_area.clear()
        self.dropdown_level_type.clear()
        self.textEdit_dialogueNames.clear()
        if self.dropdown_sdat.currentIndex() != -1:
            self.trees_sdat[self.dropdown_sdat.currentIndex()].hide()
        self.dropdown_sdat.clear()
        self.button_patches_apply.setDisabled(True)

    def exportCall(self, item: QtWidgets.QTreeWidgetItem):
        dialog = QtWidgets.QFileDialog(
                self,
                "Export File",
                item.text(1),
                "Supported Export Formats (*.bin *.txt *.bmp *.vx);;All Files (*)",
                options=QtWidgets.QFileDialog.Option.DontUseNativeDialog,
                )
        dialog.setAcceptMode(dialog.AcceptMode.AcceptSave)
        dialog.setFileMode(dialog.FileMode.AnyFile)
        dialog.setLabelText(QtWidgets.QFileDialog.DialogLabel.Accept, "Export")
        dialog.setLabelText(QtWidgets.QFileDialog.DialogLabel.FileName, "Output Destination:")
        if dialog.exec(): # if you saved a file
            dialog2 = QtWidgets.QMessageBox()
            dialog2.setWindowTitle("Export Status")
            dialog2.setWindowIcon(QtGui.QIcon(PATH_ROOT + 'icons/information'))
            dialog2.setText("File export failed!")
            selectedFiles = dialog.selectedFiles()
            path = selectedFiles[0][:selectedFiles[0].rfind("/")]
            name = selectedFiles[0].split("/")[-1]
            print(path, name)
            dialog_formatSelect = QtWidgets.QDialog(self)
            dialog_formatSelect.setWindowTitle("Choose format and compression")
            dropdown_formatSelect = QtWidgets.QComboBox(dialog_formatSelect)
            dropdown_formatSelect.addItems(["Raw", "English dialogue", "Bitmap"])
            if isVXSupported:
                dropdown_formatSelect.addItem("VX")
            dropdown_compressSelect = QtWidgets.QComboBox(dialog_formatSelect)
            dropdown_compressSelect.addItems(["No compression change", "compression", "decompression"])
            dropdown_compressSelect.currentIndexChanged.connect(lambda: dropdown_compresstypeSelect.setDisabled(dropdown_compressSelect.currentIndex() == 0))
            dropdown_compresstypeSelect = QtWidgets.QComboBox(dialog_formatSelect)
            dropdown_compresstypeSelect.addItems(["LZ10", "BLZ"])
            dropdown_compresstypeSelect.setDisabled(True)
            button_OK = QtWidgets.QPushButton("OK", dialog_formatSelect)
            button_OK.pressed.connect(lambda: dialog_formatSelect.close())
            button_OK.pressed.connect(lambda: dialog_formatSelect.setResult(1))
            dialog_formatSelect.setLayout(QtWidgets.QGridLayout())
            dialog_formatSelect.setMinimumWidth(350)
            dialog_formatSelect.layout().addWidget(dropdown_formatSelect, 0,0,1,2)
            dialog_formatSelect.layout().addWidget(dropdown_compressSelect, 1,0,1,1)
            dialog_formatSelect.layout().addWidget(dropdown_compresstypeSelect, 1,1,1,1)
            dialog_formatSelect.layout().addWidget(button_OK, 2,0,1,2)
            if dialog_formatSelect.exec():
                print("Selected: " + dropdown_formatSelect.currentText() + ", " + dropdown_compressSelect.currentText())
                print("Item: " + item.text(0))
                if item != None:
                    fileInfo = self.file_fromItem(item)
                    if fileInfo == None:
                        dialog2.setText("no file could be exported!\nmake sure to select a file before trying to export.")
                        dialog2.exec()
                        return
                    elif fileInfo.data is None:
                        dialog2.setText("The item you are trying to export returned empty data!\nmake sure to select a real file before trying to export.")
                        dialog2.exec()
                        return
                    else:
                        fileData = fileInfo.data
                    if not isinstance(fileInfo.data, (bytes, bytearray)): # both bytes and bytearray are essentially the same, but need to be checked for separately
                        # fileInfo.data is not the expected data
                        if isinstance(fileInfo.data, tuple):
                            fileData = fileInfo.data[1]
                        if hasattr(fileData, "save"):
                            fileData = fileData.save()
                        print(fileData)
                        if isinstance(fileData, tuple):
                            fileData = fileData[0]
                    extract_result = False
                    if not "Folder" in item.text(2): # if file
                        extract_result = self.extract(fileData, name=name, path=path, format=dropdown_formatSelect.currentText(), compress=[dropdown_compressSelect.currentText(), dropdown_compresstypeSelect.currentText()])
                        dialog2.setText(f"file \"{item.text(1)}\" exported!")
                    else: # if folder
                        folder_path = os.path.join(selectedFiles[0]) # here, "file name" specifies folder name instead
                        if os.path.exists(folder_path) == False:
                            print("Folder " + folder_path  + " will be created")
                            os.makedirs(folder_path)
                        else:
                            print("Folder " + folder_path  + " will be used")
                        print(item.childCount() - 1)
                        for i in range(item.childCount()):
                            print(item.child(i).text(0))
                            # file_fromItem gets the name automatically
                            fileInfo = self.file_fromItem(item.child(i))
                            extract_result_2 = self.extract(fileInfo.data, fileInfo.name, path=folder_path, format=dropdown_formatSelect.currentText(), compress=[dropdown_compressSelect.currentText(), dropdown_compresstypeSelect.currentText()])#, w.fileToEdit_name.replace(".Folder", "/")
                            if extract_result_2: # if at least one file exported
                                extract_result = True # consider this successful
                            #str(w.tree.currentItem().child(i).text(1) + "." + w.tree.currentItem().child(i).text(2)), 
                        dialog2.setText(f"folder \"{item.text(1)}\" exported!")
                    if not extract_result:
                        dialog2.setText("Export aborted.")
                    dialog2.exec()

    def getFileData(self, selectedFiles: list[str], isFolder: bool=False, fileInfo: FileInfo=None, dialog_err: QtWidgets.QMessageBox=None):
        if dialog_err is None:
            dialog_err = QtWidgets.QMessageBox()
            dialog_err.setWindowTitle("Import Status")
            dialog_err.setWindowIcon(QtGui.QIcon(PATH_ROOT + 'icons/information'))
            dialog_err.setText("Failed to fetch data from selected files!")
        file_obj = None
        if fileInfo is not None and not isFolder and str(selectedFiles[0]).split("/")[-1].split(".")[1] == "txt" and re.search(REGEX_PARTITION, str(selectedFiles[0]).split("/")[-1].split(".")[0]): # fileExt and fileName
            file_obj = lib.dialogue.DialogueFile(fileInfo.data) # object created before loop to improve performance
        for file in selectedFiles:
            try:
                fileName = str(file).split("/")[-1].split(".")[0]
                fileExt = str(file).split("/")[-1].split(".")[-1]
            except IndexError:
                fileName = ""
                fileExt = ""
            if not isFolder:
                with open(file, 'rb') as f:
                    fileEdited = f.read()
                    #print(fileExt)
                    # find a way to get attr and replace data at correct index.. maybe it's better to just save ROM and patch
                    #self.rom.files[self.rom.files.index(self.file_fromItem(item).data)]
                    supported_list = ["txt", "bmp",
                                        "swar", "sbnk", "ssar", "sseq",
                                        "cmp", "blz", "lz", "lz10", "lz77", 
                                        "dec", "declz", "declz10", "declz77", "decblz",
                                        "bin", "vx", ""]
                    #print(selectedFiles)
                    print(f.name)
                    #print(fileName + "." + fileExt)
                    if not any(supported == fileExt.lower() for supported in supported_list): # unknown
                        dialog_err.exec()
                        return
                    if fileExt == "txt": # english text file
                        # match the indicator that the file is a chunk of the original file
                        if ("en" in fileName or "jp" in fileName) and (re.search(REGEX_PARTITION, fileName) and isinstance(file_obj, lib.dialogue.DialogueFile)):
                            file_obj.text_list[int(fileName.split("_")[-1])] = fileEdited.decode("utf-8") # add file text to object
                            if selectedFiles.index(file) == len(selectedFiles)-1: # if at last selected file
                                data = file_obj.toBytes() # generate final binary to import (done only once to improve performance)
                        else: #the file was generated in forced dialogue state or in an older version
                            print("no DialogueFile associated with ", fileName)
                            try:
                                if "en" in fileName:
                                    data = bytearray(lib.dialogue.DialogueFile.textToBin(fileEdited.decode("utf-8"), self.gamedat.charmaps["en"]))
                                elif "jp" in fileName:
                                    data = bytearray(lib.dialogue.DialogueFile.textToBin(fileEdited.decode("utf-8"), self.gamedat.charmaps["jp"]))
                                else:
                                    data = bytearray(lib.dialogue.DialogueFile.textToBin(fileEdited.decode("utf-8")))
                            except RuntimeError as e:
                                print(e)
                                dialog_err.setText("Unable to properly parse dialogue data!\nIf this file was exported on a previous version of the editor,\nmake sure the special commands like \"COUNTER\" (0xF9) have the updated name.")
                                dialog_err.exec()
                                return
                    elif fileExt == "bmp":
                        img = QtGui.QImage()
                        img.load(file)
                        for member in lib.datconv.CompressionAlgorithmEnum:
                            if member.depth == img.depth():
                                algorithm = member
                        data = lib.datconv.qtToBin(img, algorithm=algorithm)
                    elif fileExt == "blz":
                        try:
                            data = bytearray(ndspy.codeCompression.decompress(fileEdited))
                        except TypeError as e:
                            print(e)
                            QtWidgets.QMessageBox.critical(
                            self,
                            "Compression Failed",
                            str(e + "\nMake sure the file has the correct extension.")
                            )
                            print("Aborted file replacement.")
                            return
                    elif fileExt == "cmp" or ("lz" in fileExt and not "dec" in fileExt):
                        try:
                            data = bytearray(ndspy.lz10.decompress(fileEdited))
                        except TypeError as e:
                            print(e)
                            QtWidgets.QMessageBox.critical(
                            self,
                            "Decompression Failed",
                            str(e + "\nMake sure the file has the correct extension.")
                            )
                            print("Aborted file replacement.")
                            return
                    elif fileExt == "decblz":
                        data = bytearray(ndspy.codeCompression.compress(fileEdited))
                        data += bytearray((-len(data)) & 0xF) # 16-byte padding
                    elif "dec" in fileExt:
                        data = bytearray(ndspy.lz10.compress(fileEdited))
                        data += bytearray((-len(data)) & 3) # 4-byte padding
                    else: # raw data
                        data = bytearray(fileEdited)
            else:
                print("folder import")
                if fileExt == "vx":
                    print("is vx")
                    if not isVXSupported:
                        QtWidgets.QMessageBox.critical(
                            self,
                            "Unavailable feature",
                            "The editor cannot perform VX import due to dependency issues.\nMake sure the actimagine library is installed in the appropriate directory."
                        )
                        return
                    self.progressShow()
                    self.progressUpdate(0, "Loading folder", False)
                    act = lib.act.ActImagine()
                    try:
                        import_vxfolder_iter = act.import_vxfolder(file)
                    except Exception as e:
                        print(e)
                        print("This folder is not formatted properly!")
                        self.progressHide()
                        return
                    self.progressUpdate(0, "Preparing encoding")
                    for i, _ in enumerate(import_vxfolder_iter):
                        self.progressUpdate(50, f"Preparing encoding (processing frame {i+1}/???)")
                    self.progressUpdate(100, "Preparing encoding")
                    vframe_strategy = lib.actEncVStrats.SimpleKeyframeOnly()
                    aframe_strategy = lib.actEncAStrats.SimplePulseExtend()
                    for i, avframe in enumerate(act.avframes):
                        avframe.encode(avframe.vframe.plane_buffers, vframe_strategy, aframe_strategy)
                        self.progressUpdate(int(((i+1)/act.frames_qty)*100), f"Encoding VX folder (frame {i+1}/{act.frames_qty})")
                    data = act.save_vx()
                    self.progressHide()
                else:
                    print("not a special folder")
                    QtWidgets.QMessageBox.information(
                        self,
                        "Unknown Format",
                        "The editor does not know what to do with this folder.\nIf you want it to be treated as a VX folder, please add \".vx\" at the end of its name."
                    )
                    return
        return data

    def switch_dialogMode(self, dialog: QtWidgets.QFileDialog):
        nameFilters = dialog.nameFilters()
        index = nameFilters.index(dialog.selectedNameFilter())
        dialog.setFileMode([QtWidgets.QFileDialog.FileMode.ExistingFiles, QtWidgets.QFileDialog.FileMode.Directory][index])
        dialog.setNameFilters([nameFilters[0], nameFilters[1]]) # setting to directory removes non-directory filters, so fix that
        dialog.selectNameFilter(dialog.nameFilters()[index]) # resetting filters resets selection, so re-select desired option

    def replacebynameCall(self):
        if hasattr(w.rom, "name"):
            dialog = QtWidgets.QFileDialog(
                self,
                "Import File",
                "",
                "All Files (*);;Directories",
                options=QtWidgets.QFileDialog.Option.DontUseNativeDialog,
                )
            dialog.filterSelected.connect(lambda: self.switch_dialogMode(dialog))
            dialog.setLabelText(QtWidgets.QFileDialog.DialogLabel.Accept, "Import")
            dialog.setLabelText(QtWidgets.QFileDialog.DialogLabel.FileName, "ROM filesystem file:")
            if dialog.exec():
                isFolder = dialog.selectedNameFilter() == "Directories"
                selectedFiles = dialog.selectedFiles()
                dialog2 = QtWidgets.QMessageBox()
                dialog2.setWindowTitle("Import Status")
                dialog2.setWindowIcon(QtGui.QIcon(PATH_ROOT + 'icons/information'))
                dialog2.setText("File \"" + str(selectedFiles[0]).split("/")[-1] + "\" imported!")
                data = self.getFileData(selectedFiles, isFolder)
                fileName = str(selectedFiles[0]).split("/")[-1]
                if str(selectedFiles[0]).split("/")[-1].removesuffix("']") in str(self.rom.filenames): # if file you're trying to replace is in ROM
                    w.rom.setFileByName(fileName, data)
                elif str(selectedFiles[0]).split("/")[-1].split(".")[0] in [filename[filename.rfind(" ")+1:filename.find(".")] for filename in str(self.rom.filenames).split("\n")]: # if filename of file(without extension) you're trying to replace is in ROM
                    w.rom.files[w.rom.filenames.idOf(fileName+".bin")] = data
                else:
                    dialog2.setText(
                        "File \"" + str(selectedFiles[0]).split("/")[-1].removesuffix("']") + "\" not found in game files.\n"+
                        "Please select a file that has the same name as an existing file within the ROM."
                    )
                self.treeCall()
                dialog2.exec()

    def insertCall(self):
        if hasattr(w.rom, "name"):
            dialog = QtWidgets.QFileDialog(
                self,
                "Imoort File",
                "",
                "All Files (*);;Directories",
                options=QtWidgets.QFileDialog.Option.DontUseNativeDialog,
                )
            dialog.setFileMode(QtWidgets.QFileDialog.FileMode.ExistingFiles) # allow more than one file to be selected
            dialog.filterSelected.connect(lambda: self.switch_dialogMode(dialog))
            dialog.setLabelText(QtWidgets.QFileDialog.DialogLabel.Accept, "Import")
            dialog.setLabelText(QtWidgets.QFileDialog.DialogLabel.FileName, "file to insert:")
            if dialog.exec():
                isFolder = dialog.selectedNameFilter() == "Directories"
                selectedFiles = dialog.selectedFiles()
                dialog_settings = QtWidgets.QDialog()
                dialog_settings.setWindowTitle("Import Settings")
                button_OK = QtWidgets.QPushButton("OK", dialog_settings)
                button_OK.pressed.connect(lambda: dialog_settings.close())
                button_OK.pressed.connect(lambda: dialog_settings.setResult(1))
                lineedit_folderName = QtWidgets.QLineEdit(dialog_settings)
                lineedit_folderName.setPlaceholderText("Folder name")
                lineedit_folderName.setValidator(QtGui.QRegularExpressionValidator(QtCore.QRegularExpression(REGEX_FAT.replace("/", ""))))
                dialog_settings.setLayout(QtWidgets.QGridLayout())
                dialog_settings.layout().addWidget(lineedit_folderName, 0,0)
                dialog_settings.layout().addWidget(button_OK, 1,0)
                if dialog_settings.exec():
                    dialog_err = QtWidgets.QMessageBox()
                    dialog_err.setWindowTitle("Import Status")
                    dialog_err.setWindowIcon(QtGui.QIcon(PATH_ROOT + 'icons/information'))
                    dialog_err.setText("File \"" + str(selectedFiles[0]).split("/")[-1] + "\" imported!")
                    data = self.getFileData(selectedFiles, isFolder)
                    if data is not None:
                        fileName = str(selectedFiles[0]).split("/")[-1]
                        folderName = lineedit_folderName.text()
                        fileID = -1
                        if folderName == "":
                            fileID = self.rom.filenames.firstID+len(self.rom.filenames.files)
                            self.rom.filenames.files.append(fileName)
                        elif self.rom.filenames.subfolder(folderName) is None:
                            folder_current = self.rom.filenames
                            for subfolderName in folderName.split("/"):
                                if folder_current.subfolder(subfolderName) is None:
                                    folder_current.folders.append((subfolderName, ndspy.fnt.Folder(None, None, folder_current.firstID+self.getFolderSize(folder_current))))
                                folder_current = folder_current.subfolder(subfolderName) # pass reference for next iteration
                            fileID = folder_current.firstID+len(folder_current.files)
                            folder_current.files.append(fileName)
                        else:
                            folder = self.rom.filenames.subfolder(folderName)
                            fileID = folder.firstID+len(folder.files)
                            folder.files.append(fileName)
                        self.rom.files.insert(fileID, data)
                        self.updateFolderFirstIDs()
                        self.loadFat()
                        #print(len(self.rom.files), fileID)
                        self.treeUpdate()
                        dialog_err.exec()

    def replaceCall(self, item: QtWidgets.QTreeWidgetItem):
        if hasattr(w.rom, "name"):
            dialog = QtWidgets.QFileDialog(
                self,
                "Import File",
                "",
                "All Files (*);;Directories",
                options=QtWidgets.QFileDialog.Option.DontUseNativeDialog,
                )
            dialog.setFileMode(QtWidgets.QFileDialog.FileMode.ExistingFiles) # allow more than one file to be selected
            dialog.filterSelected.connect(lambda: self.switch_dialogMode(dialog))
            dialog.setLabelText(QtWidgets.QFileDialog.DialogLabel.Accept, "Import")
            dialog.setLabelText(QtWidgets.QFileDialog.DialogLabel.FileName, "Source:")
            if dialog.exec(): # if file you're trying to replace is in ROM
                    isFolder = dialog.selectedNameFilter() == "Directories"
                    selectedFiles = dialog.selectedFiles()
                    dialog2 = QtWidgets.QMessageBox()
                    dialog2.setWindowTitle("Import Status")
                    dialog2.setWindowIcon(QtGui.QIcon(PATH_ROOT + 'icons/information'))
                    dialog2.setText("File import failed!")
                    fileInfo = self.file_fromItem(item)
                    if fileInfo is None or fileInfo.objects[0] is None:
                        dialog2.exec()
                        return
                    data = self.getFileData(selectedFiles, isFolder, fileInfo, dialog2)
                    if isinstance(fileInfo.objects[0], bytearray): # other
                            data_i = fileInfo.objects[0].index(fileInfo.data)
                            fileInfo.objects[0][data_i:data_i+len(fileInfo.data)] = data
                            print(data[:0x15].hex())
                    elif len(fileInfo.objects) == 1: # rom files
                        data_i = fileInfo.objects[0].index(fileInfo.data)
                        fileInfo.objects[0][data_i] = data
                        print(data[:0x15].hex())
                    elif any(x for x in self.sdats[self.dropdown_sdat.currentIndex()].__dict__.values() if x == fileInfo.objects[2]):
                        #SDAT. this code is very experimental and should not be expected to work perfectly
                        for key, value in self.sdats[self.dropdown_sdat.currentIndex()].__dict__.items():
                            if value == fileInfo.objects[2]:
                                categoryName = key
                                break
                        newName = selectedFiles[0].split("/")[-1].split(".")[0]
                        if len(fileInfo.objects) > 3: # object listed within object in one of the sdat sections
                            oldObject = fileInfo.objects[-1] # the most specific object
                        else: # if data can only be bytes, this else should be removed, because bytes does not have "fromFile"
                            oldObject = fileInfo.data
                        try:
                            newObject = type(oldObject).fromFile(selectedFiles[0])
                        except Exception as e:
                            print(e)
                            dialog2.exec()
                            return
                        if isinstance(oldObject, ndspy.soundArchive.soundSequenceArchive.soundSequence.SSEQ): # bankID fix (defaults to 0)
                            #newObject.unk02 = oldObject.unk02
                            newObject.bankID = oldObject.bankID
                            #newObject.volume = oldObject.volume
                            #newObject.channelPressure = oldObject.channelPressure
                            #newObject.polyphonicPressure = oldObject.polyphonicPressure
                            #newObject.playerID = oldObject.playerID
                            #for sseq in fileInfo.objects[2]:
                            #    if sseq[0] == fileName:
                            #        newObject.bankID = sseq[1].bankID
                        elif isinstance(oldObject, ndspy.soundArchive.soundBank.SBNK): # waveArchiveIDs (defaults to [])
                            newObject.waveArchiveIDs = oldObject.waveArchiveIDs
                        elif isinstance(oldObject, ndspy.soundArchive.soundWaveArchive.SWAR): # waveArchiveIDs (defaults to [])
                            print(newObject.waves)
                        print(f"oldObject: {oldObject}")
                        print(f"newObject: {newObject}")
                        if fileInfo.data is None:
                            print("data is empty")
                            dialog2.exec()
                            return
                        try:
                            #print(fileInfo.objects[-1] in fileInfo.objects[2][0])
                            if hasattr(fileInfo.objects[-2], "waves"): # SWAR
                                fileInfo.objects[-2].waves[fileInfo.objects[-2].waves.index(fileInfo.objects[-1])] = (newObject)
                            elif hasattr(fileInfo.objects[-2], "sequences"): # SSAR
                                fileInfo.objects[-2].sequences[fileInfo.objects[-2].sequences.index(fileInfo.objects[-1])] = (newObject)
                            elif fileInfo.objects[-1] == fileInfo.objects[3]: # category object
                                objectIndex = next(i for i, x in enumerate(fileInfo.objects[2]) if fileInfo.objects[3] in x) # index of category obj in category
                                fileInfo.objects[2][objectIndex] = (newName, newObject)
                            else:
                                raise NotImplementedError
                        except Exception as e:
                            print(type(e), e)
                            print(f"Object of type {type(fileInfo.objects[-1])} unhandled")
                            dialog2.exec()
                            return
                        setattr(self.sdats[self.dropdown_sdat.currentIndex()], categoryName, fileInfo.objects[2])
                        fileInfo.objects[0][self.sdats[self.dropdown_sdat.currentIndex()].fileID] = self.sdats[self.dropdown_sdat.currentIndex()].save() # save sdat to its parent object
                        self.treeSdatUpdate() # refresh tree to avoid interactions with files that are not in the new state
                    else: # subfile
                        for file in fileInfo.objects[0]:
                            if fileInfo.data in file:
                                fileInfo.objects[0][fileInfo.objects[0].index(file)][file.index(fileInfo.data):file.index(fileInfo.data)+len(fileInfo.data)] = data
                            
                    dialog2.setText("File \"" + str(selectedFiles[0]).split("/")[-1] + "\" imported!")
                    dialog2.exec()
                    self.treeCall()

    def updateFolderFirstIDs(self, start_path: str=""): # recursively search for all folders and adjust their firstID
        if start_path != "": # todo: implement start_path
            start_folder = self.rom.filenames.subfolder(start_path)
        else:
            start_folder = self.rom.filenames

        def recursive_iter(folder: ndspy.fnt.Folder, next_firstID: int):
            for folder_i, folder_t in enumerate(folder.folders):
                if folder_i == 0: # for the first folder, firstID is easy to determine
                    folder_t[1].firstID = folder.firstID+len(folder.files)
                else: # get the value set earlier
                    folder_t[1].firstID = next_firstID
                next_firstID = recursive_iter(folder_t[1], next_firstID)
            if len(folder.folders) == 0: # if we reached the deepest point
                next_firstID = folder.firstID+len(folder.files) # set the first ID for the next folder
                #print("next", next_firstID, folder.files)
            return next_firstID
        recursive_iter(start_folder, None)

    def getFolderSize(self, folder: ndspy.fnt.Folder):
        """Get the amount of files in the given folder from the filename table"""
        folder_current = folder
        while len(folder_current.folders) > 0:
            folder_current = folder_current.folders[-1][1] # get the folder with the highest firstID
        return (folder_current.firstID-folder.firstID)+len(folder_current.files)  
    
    def deleteCall(self, item: QtWidgets.QTreeWidgetItem):
        fileInfo = self.file_fromItem(item)
        if len(fileInfo.objects) == 1:
            fileID = int(item.text(0))
            path = self.rom.filenames.filenameOf(fileID)
            if item.text(2) != "Folder":
                self.rom.files.pop(fileID)
                print("removing", end=" ")
                if path is not None:
                    print(path)
                    if "/" in path:
                        path_folder = path[:path.rfind("/")]
                        folder = self.rom.filenames.subfolder(path_folder)
                        folder.files.pop(fileID-folder.firstID)
                    else:
                        self.rom.filenames.files.pop(fileID-self.rom.filenames.firstID)
                else:
                    print(f"overlay9_{fileID:04}")
                    self.rom.arm9OverlayTable[fileID*0x20:fileID*0x20+0x20] = b''
                    self.rom.filenames.firstID -= 1
            else:
                if int(item.text(0)) == 0:
                    del self.rom.files[:self.rom.filenames.firstID]
                    self.rom.arm9OverlayTable = b''
                    self.rom.filenames.firstID = 0
                else:
                    folderName = item.text(1)
                    path_folder_parent = "/".join(path.split("/")[:path.split("/").index(folderName)])
                    if path_folder_parent != "":
                        folder_parent = self.rom.filenames.subfolder(path_folder_parent)
                    else:
                        folder_parent = self.rom.filenames
                    folder_i, string, folder = [(i, string, folder) for i, (string, folder) in enumerate(folder_parent.folders) if folder.firstID == fileID][0]
                    print("removing", string)
                    del self.rom.files[folder.firstID:folder.firstID+self.getFolderSize(folder)]
                    folder_parent.folders.pop(folder_i)
            self.loadFat()
            self.updateFolderFirstIDs() # to prevent a fileID gap, which causes filename-data misalignment
        else: # not in self.rom.files
            raise NotImplementedError
        self.treeUpdate()

    def switch_theme(self, isupdate=False):
        if isupdate == False:
            self.theme_index = self.dropdown_theme.currentIndex()
            lib.ini_rw.write(self)
        else:
            self.dropdown_theme.setCurrentIndex(self.theme_index) # Update dropdown with current option
        app: QtWidgets.QMainWindow = QtWidgets.QApplication.instance()
        app.setStyleSheet("QComboBox QAbstractItemView {background-color: palette(base);}")
        if self.theme_index < len(QtWidgets.QStyleFactory.keys()):
            app.setStyle(self.dropdown_theme.currentText())
        else:
            if os.path.exists('theme\\custom_theme.qss'):
                app.setStyleSheet(open('theme\\custom_theme.qss').read())
            else:
                os.mkdir("theme")
                open('theme\\custom_theme.qss', "w")
                dialog = QtWidgets.QMessageBox()
                dialog.setWindowTitle("No custom stylesheet found")
                dialog.setWindowIcon(QtGui.QIcon(PATH_ROOT + 'icons/exclamation'))
                dialog.setText("No custom stylesheet was found in location \"theme\\custom_theme.qss\".\nAn empty file has been created there.\nPlease put the contents of your custom stylesheet in it.\nIf you wish to create one yourself but do not know how, refer to this page:\nhttps://doc.qt.io/qtforpython-6.5/overviews/stylesheet-examples.html")
                dialog.exec()
    
    def display_format_toggleCall(self):
        self.displayFormatSubmenu.setDisabled(self.displayFormatSubmenu.isEnabled())
        self.widgetIcon_update(self.displayConvAction, QtGui.QIcon(PATH_ROOT + 'icons/brain'), QtGui.QIcon(PATH_ROOT + 'icons/document-binary'))
        self.treeCall()

    def value_update_Call(self, var, val, istreecall=True):
        #print(f"{self.field_address.value():08X}" + " - " + f"{self.base_address:08X}")
        setattr(self, var, val)
        if istreecall:
            self.treeCall()

    def updateDialoguePreview(self):
        if self.fileDisplayState != "Dialogue": return
        if not self.checkbox_preview.isChecked(): return
        p = self.file_content_text.textCursor().position()
        text = self.file_content_text.toPlainText()
        newpage = self.file_content_text.charmap.dict_byte_to_unicode[(0xfd,)]
        is_mugshot = bool(text.find(self.file_content_text.charmap.dict_byte_to_unicode[(0xf3, None)].split(" ")[0]) != -1)
        find = text[p:].find(newpage)
        rfind = text[:p].rfind(newpage)
        viewed_text = text[rfind + len(newpage) if rfind != -1 else 0:p+find if find != -1 else len(text)]
        cursor_next = bool(viewed_text.find(newpage) != -1)
        viewed_text = viewed_text.split(newpage)[0]
        arm9_bin = self.arm9_decompressed.save()
        #print(rfind, find)
        def get_sp_command_name(*val: int | None):
            return self.file_content_text.charmap.dict_byte_to_unicode[val].split(" ")[0]
        def draw_char(chr_index: int, draw_index: int, line: int=None):
            if line is None:
                line = newline_count
            painter_text.drawImage(
                (draw_index%chars_per_line)*font_obj.char_width,
                line*16+(draw_index//chars_per_line)*8,
                lib.datconv.binToQt(
                    font_obj.chr_data[chr_index*font_obj.indexing_space:(chr_index+1)*font_obj.indexing_space],
                    self.GFX_PALETTES[1][color_index*2:],
                    lib.datconv.CompressionAlgorithmEnum.ONEBPP,
                    1, 1, math.ceil(font_obj.char_width/8)*8, font_obj.char_height
                )
            )
        def draw_namechar(chr_index: int, draw_index: int):
            painter_name.drawImage(
                draw_index*8,
                0,
                lib.datconv.binToQt(
                    arm9_bin[self.gamedat.arm9Addrs["dialogue font"]+chr_index*64:self.gamedat.arm9Addrs["dialogue font"]+(chr_index+1)*64],
                    lib.gamedat.DIALOGUE_BOX_PALETTE,
                    lib.datconv.CompressionAlgorithmEnum.EIGHTBPP,
                    1, 1
                )
            )
        def draw_name(name_index: int):
            """Returns the name length"""
            key = "dialogue names "
            gfx_offset_tiles = 0
            if self.file_content_text.charmap in [lib.dialogue.CHARMAP_DIALOGUE_ZX_JP, lib.dialogue.CHARMAP_DIALOGUE_ZXA_JP]:
                key += "jp"
                name_charmap = lib.dialogue.CHARMAP_DIALOGUENAME_ZX_JP
                if not "ROCKMAN" in self.rom.name.decode():
                    gfx_offset_tiles = 0x5D # todo: make this a constant
            else:
                key += "en"
                name_charmap = lib.dialogue.CHARMAP_DIALOGUENAME_ZX_EN
            addr_namelist = self.gamedat.arm9Addrs[key]
            name: str = lib.dialogue.DialogueFile.binToText(arm9_bin[addr_namelist+name_index*0x0C:addr_namelist+(name_index+1)*0x0C], name_charmap)
            name = name[:name.find(name_charmap.dict_byte_to_unicode[(0xFF,)])]
            #print(name)
            for char_i, char in enumerate(name):
                draw_namechar(name_charmap.dict_unicode_to_byte[char][0]+gfx_offset_tiles, ((box_width//8)-len(name)+char_i if placement_right else char_i))
            return len(name)
        def draw_box_tile(tile_x: int, tile_y: int, tile_idx: int, flip_h: bool=False, flip_v: bool=False, transparent: bool=False, is_extra: bool=False):
            arm9_addr = self.gamedat.arm9Addrs["dialogue box extra"] if is_extra else self.gamedat.arm9Addrs["dialogue box"]
            painter_box.drawImage(
                tile_x*8,
                tile_y*8,
                lib.datconv.binToQt(
                    arm9_bin[arm9_addr+tile_idx*64:arm9_addr+(tile_idx+1)*64],
                    [0x00000000]+lib.gamedat.DIALOGUE_BOX_PALETTE[1:] if transparent else lib.gamedat.DIALOGUE_BOX_PALETTE,
                    lib.datconv.CompressionAlgorithmEnum.EIGHTBPP,
                    1, 1
                ).mirrored(flip_h, flip_v)
            )
        def draw_box_tile_range(tile_x: int, tile_y: int, length: int, tile_init: int, tile_repeat: int, tile_end: int, vertical: bool = False, flip_h: bool=False, flip_v: bool=False, transparent: bool=False, is_extra: bool=False):
            length -= 1
            if vertical:
                draw_box_tile(tile_x, tile_y, tile_end if flip_v else tile_init, flip_h=flip_h, flip_v=flip_v, transparent=transparent, is_extra=is_extra)
                for pos in range(tile_y+1, tile_y+1+length):
                    draw_box_tile(tile_x, pos, tile_repeat, flip_h=flip_h, flip_v=flip_v, transparent=transparent, is_extra=is_extra)
                draw_box_tile(tile_x, tile_y+length, tile_init if flip_v else tile_end, flip_h=flip_h, flip_v=flip_v, transparent=transparent, is_extra=is_extra)
            else:
                draw_box_tile(tile_x, tile_y, tile_end if flip_h else tile_init, flip_h=flip_h, flip_v=flip_v, transparent=transparent, is_extra=is_extra)
                for pos in range(tile_x+1, tile_x+1+length):
                    draw_box_tile(pos, tile_y, tile_repeat, flip_h=flip_h, flip_v=flip_v, transparent=transparent, is_extra=is_extra)
                draw_box_tile(tile_x+length, tile_y, tile_init if flip_h else tile_end, flip_h=flip_h, flip_v=flip_v, transparent=transparent, is_extra=is_extra)
        def draw_box_ZX():
            if "talk_" in self.fileToEdit_name:
                if is_mugshot:
                    # Mugshot
                    #top
                    draw_box_tile_range(
                        box_width//8+1 if placement_right else 0, 0,
                        MUGSHOT_WIDTH_TILES+2, 0x0, 0x1, 0x2,
                        flip_h=placement_right, transparent=True
                    )
                    #left
                    draw_box_tile_range(
                        box_width//8+MUGSHOT_WIDTH_TILES+2 if placement_right else 0, 1,
                        MUGSHOT_HEIGHT_TILES-2, 0x7, 0xB, 0xE,
                        vertical=True, flip_h=placement_right
                    )
                    draw_box_tile(
                        box_width//8+MUGSHOT_WIDTH_TILES+2 if placement_right else 0, MUGSHOT_HEIGHT_TILES-1,
                        0x10, flip_h=placement_right
                    )
                    #bottom
                    draw_box_tile_range(
                        box_width//8+1 if placement_right else 0, MUGSHOT_HEIGHT_TILES,
                        MUGSHOT_WIDTH_TILES+2, 0x13, 0x14, 0x15,
                        flip_h=placement_right
                    )
                    #right
                    draw_box_tile_range(
                        box_width//8 + 1 if placement_right else MUGSHOT_WIDTH_TILES+1, 1,
                        MUGSHOT_HEIGHT_TILES-1, 0x9, 0xC, 0x18 if cursor_next and placement_right else 0x11,
                        vertical=True, flip_h=placement_right
                    )
                    # Nameplate
                    draw_box_tile_range(
                        0 if placement_right else MUGSHOT_WIDTH_TILES+2+name_len, 0,
                        box_width//8-name_len+1, 0x4, 0x5, 0x6,
                        flip_h=placement_right
                    )
                    # Right border
                    draw_box_tile_range(
                        0 if placement_right else MUGSHOT_WIDTH_TILES+2+box_width//8, 1,
                        MUGSHOT_HEIGHT_TILES-2, 0xA, 0xD, 0xF,
                        vertical=True, flip_h=placement_right
                    )
                    draw_box_tile(
                        0 if placement_right else MUGSHOT_WIDTH_TILES+2+box_width//8, MUGSHOT_HEIGHT_TILES-1,
                        0x17 if cursor_next and not placement_right else 0x12, flip_h=placement_right
                    )
                    # Bottom border
                    draw_box_tile_range(
                        0 if placement_right else MUGSHOT_WIDTH_TILES+1, MUGSHOT_HEIGHT_TILES,
                        box_width//8+2, 0x15, 0x16, 0x13,
                        flip_h=placement_right
                    )
                else: # one-line dialogue box
                    draw_box_tile(0, 0, 0x0, transparent=True, is_extra=True)
                    draw_box_tile_range(
                        1, 0,
                        box_width//8, 0x1, 0x2, 0x2,
                        transparent=True, is_extra=True
                    )
                    draw_box_tile(box_width//8 + 1, 0, 0x0, transparent=True, is_extra=True)

                    draw_box_tile(0, 1, 0x3, is_extra=True)
                    draw_box_tile_range(
                        1, 1,
                        box_width//8, 0x4, 0x4, 0x4,
                        transparent=True, is_extra=True
                    )
                    draw_box_tile(box_width//8 + 1, 1, 0x5, is_extra=True)

                    draw_box_tile(0, 2, 0x6, is_extra=True)
                    draw_box_tile_range(
                        1, 2,
                        box_width//8, 0x4, 0x4, 0x4,
                        transparent=True, is_extra=True
                    )
                    draw_box_tile(box_width//8 + 1, 2, 0x7, is_extra=True)

                    draw_box_tile(0, 3, 0x8, transparent=True, is_extra=True)
                    draw_box_tile_range(
                        1, 3,
                        box_width//8, 0x9, 0xA, 0xA,
                        transparent=True, is_extra=True
                    )
                    draw_box_tile(box_width//8 + 1, 3, 0x8, transparent=True, is_extra=True)
        def draw_box_ZXA():
            if "talk_" in self.fileToEdit_name:
                # Mugshot
                #top
                draw_box_tile_range(
                    box_width//8+1 if placement_right else 0, 0,
                    MUGSHOT_WIDTH_TILES+2, 0x0, 0x1, 0x2,
                    flip_h=placement_right, transparent=True
                )
                #left
                draw_box_tile(box_width//8+MUGSHOT_WIDTH_TILES+2 if placement_right else 0, 1, 0x9, flip_h=placement_right)
                draw_box_tile(box_width//8+MUGSHOT_WIDTH_TILES+2 if placement_right else 0, 2, 0xD, flip_h=placement_right)
                draw_box_tile(box_width//8+MUGSHOT_WIDTH_TILES+2 if placement_right else 0, 3, 0x10, flip_h=placement_right)
                draw_box_tile(box_width//8+MUGSHOT_WIDTH_TILES+2 if placement_right else 0, 4, 0x13, flip_h=placement_right)
                draw_box_tile(box_width//8+MUGSHOT_WIDTH_TILES+2 if placement_right else 0, 5, 0x15, flip_h=placement_right)
                draw_box_tile(box_width//8+MUGSHOT_WIDTH_TILES+2 if placement_right else 0, 6, 0x17, flip_h=placement_right)
                #bottom
                draw_box_tile_range(
                    box_width//8+1 if placement_right else 0, 7,
                    MUGSHOT_WIDTH_TILES+2, 0x1B, 0x1C, 0x1D,
                    flip_h=placement_right
                )
                #right
                draw_box_tile_range(
                    box_width//8+1 if placement_right else MUGSHOT_WIDTH_TILES+1, 1,
                    3, 0xB, 0xE, 0x11,
                    vertical=True, flip_h=placement_right
                )
                draw_box_tile_range(
                    box_width//8+1 if placement_right else MUGSHOT_WIDTH_TILES+1, 4,
                    3, 0xE, 0xE, 0xE,
                    vertical=True, flip_h=placement_right
                )
                # Nameplate
                draw_box_tile_range(
                    box_width//8-name_len+1-2 if placement_right else MUGSHOT_WIDTH_TILES+2+name_len, 0,
                    2, 0x4, 0x4, 0x5,
                    flip_h=placement_right
                )
                draw_box_tile_range(
                    0 if placement_right else MUGSHOT_WIDTH_TILES+2+name_len+2, 0,
                    box_width//8-name_len+1-2, 0x6, 0x7, 0x8,
                    flip_h=placement_right
                )
                # Right border
                draw_box_tile(0 if placement_right else MUGSHOT_WIDTH_TILES+2+box_width//8, 1, 0xC, flip_h=placement_right)
                draw_box_tile(0 if placement_right else MUGSHOT_WIDTH_TILES+2+box_width//8, 2, 0xF, flip_h=placement_right)
                draw_box_tile(0 if placement_right else MUGSHOT_WIDTH_TILES+2+box_width//8, 3, 0x12, flip_h=placement_right)
                draw_box_tile(0 if placement_right else MUGSHOT_WIDTH_TILES+2+box_width//8, 4, 0x14, flip_h=placement_right)
                draw_box_tile(0 if placement_right else MUGSHOT_WIDTH_TILES+2+box_width//8, 5, 0x16, flip_h=placement_right)
                draw_box_tile(0 if placement_right else MUGSHOT_WIDTH_TILES+2+box_width//8, 6, 0x1A, flip_h=placement_right)
                # Bottom border
                draw_box_tile_range(
                    0 if placement_right else MUGSHOT_WIDTH_TILES+2, 7,
                    box_width//8+1, 0x1C, 0x1C, 0x1E,
                    flip_h=placement_right
                )
        if viewed_text != self.gfx_view_dialogue.viewed_text or cursor_next != self.gfx_view_dialogue.cursor_next:
            #print(viewed_text)
            self.gfx_view_dialogue.viewed_text = viewed_text
            self.gfx_view_dialogue.cursor_next = cursor_next
            try:
                self.gfx_view_dialogue.scene().clear()
                if self.file_content_text.charmap == lib.dialogue.CHARMAP_DIALOGUE_ZX_EN:
                    font_bin = self.rom.getFileByName("font_pal.bin")
                elif self.file_content_text.charmap in [lib.dialogue.CHARMAP_DIALOGUE_ZX_JP, lib.dialogue.CHARMAP_DIALOGUE_ZXA_JP]:
                    font_bin = self.rom.getFileByName("font_jp.bin")
                else:
                    font_bin = self.rom.getFileByName("font_ds.bin")
                font_obj = lib.font.Font(font_bin)
                mugshot_obj = lib.graphic.GraphicSection(self.rom.getFileByName("face.bin"))
                # todo: figure out which dimensions the text has for each kind of message box
                line_count = 0
                if "talk_" in self.fileToEdit_name:
                    box_width = 184
                    line_count = 3 # different when no mugshot
                    if not is_mugshot:
                        line_count = 1
                        box_width = 240
                else:
                    if "sdisk_" in self.fileToEdit_name and self.dropdown_textindex.currentIndex() >= 2:
                        if "ZXA" in self.rom.name.decode():
                            sdisk_condition = bool(not self.dropdown_textindex.currentIndex() % 2 == 0)
                        else:
                            sdisk_condition = bool(self.dropdown_textindex.currentIndex() % 2 == 0 and self.dropdown_textindex.currentIndex() < self.dropdown_textindex.count()-1)
                        if sdisk_condition: # name
                            box_width = 208
                            line_count = 1
                        else: # desc
                            box_width = 224
                            line_count = 8
                    elif "sub_" in self.fileToEdit_name: # ZX ZXA diff needed
                        if "ZXA" in self.rom.name.decode():
                            sub_range = range(0, 115)
                        else:
                            sub_range = range(71, 130)
                        if self.dropdown_textindex.currentIndex() in sub_range:
                            box_width = 120
                            line_count = 8
                        else:
                            box_width = 240
                            line_count = 2
                    elif "sys" in self.fileToEdit_name:
                        box_width = 208
                        line_count = 1
                    else: # menu controls
                        box_width = 240
                        line_count = 2
                box_height = 16*line_count
                chars_per_line = box_width//font_obj.char_width
                graphic_mugshot = QtGui.QPixmap(8*MUGSHOT_WIDTH_TILES, 8*MUGSHOT_HEIGHT_TILES)
                graphic_mugshot.fill(0)
                graphic_name = QtGui.QPixmap(box_width, 8 if line_count == 3 else 0)
                graphic_name.fill(0)
                graphic_text = QtGui.QPixmap(box_width, box_height)
                graphic_text.fill(0)
                graphic_box = QtGui.QPixmap(8*MUGSHOT_WIDTH_TILES+box_width+8*3, graphic_text.height()+graphic_name.height()+2+(16 if not is_mugshot else 0))
                graphic_box.fill(QtCore.Qt.GlobalColor.transparent)
                if self.gfx_view_dialogue.viewed_text != "":
                    painter_text = QtGui.QPainter()
                    painter_text.begin(graphic_text)
                    painter_text.setRenderHints(QtGui.QPainter.RenderHint.Antialiasing | QtGui.QPainter.RenderHint.SmoothPixmapTransform, False)
                    painter_text.setCompositionMode(QtGui.QPainter.CompositionMode.CompositionMode_Source)
                    painter_box = QtGui.QPainter()
                    painter_box.begin(graphic_box)
                    painter_box.setRenderHints(QtGui.QPainter.RenderHint.Antialiasing | QtGui.QPainter.RenderHint.SmoothPixmapTransform, False)
                    painter_box.setCompositionMode(QtGui.QPainter.CompositionMode.CompositionMode_Source)
                    is_sp = False
                    draw_index = 0 # cursor position
                    newline_count = 0
                    color_index = 0 # color command value
                    choice_cursor = None # line on which the choice cursor is
                    placement_bottom = False
                    placement_right = False
                    name_len = 0
                    for c_i, c in enumerate(viewed_text):
                        if is_sp:
                            if c == "┤":
                                is_sp = False
                        elif c == "├":
                            is_sp = True
                            sp_command = viewed_text[c_i:c_i+viewed_text[c_i:].find("┤")+1]
                            if sp_command in self.file_content_text.charmap.dict_unicode_to_byte: # argument-less command
                                chr_index = self.file_content_text.charmap.dict_unicode_to_byte[sp_command][0]
                                if chr_index < 0xF0: # chars that aren't really special commands but have a special representation (ex.:├DPAD┤)
                                    chr_index = self.file_content_text.charmap.dict_unicode_to_byte[sp_command][0]
                                    draw_char(chr_index, draw_index)
                                    draw_index += 1
                                else:
                                    if sp_command == get_sp_command_name(0xfc,): # newline
                                        #print(f"newline (({draw_index-1}//{chars_per_line})+2)*{chars_per_line} = {((draw_index//chars_per_line)+2)*chars_per_line}")
                                        newline_count += 1
                                        draw_index = 0#(((draw_index-1)//chars_per_line)+2)*chars_per_line
                                    elif sp_command == get_sp_command_name(0xfb,): # three choices
                                        choice_cursor = 0
                            else:
                                sp_command_name = viewed_text[c_i:c_i+viewed_text[c_i:].find(" ")]
                                sp_command_arg = int(viewed_text[c_i+viewed_text[c_i:].find(" "):c_i+viewed_text[c_i:].find("┤")], 0)
                                if sp_command_name == get_sp_command_name(0xf3, None): # mugshot
                                    mughsot_index = sp_command_arg
                                    if mughsot_index != 0:
                                        painter_mugshot = QtGui.QPainter()
                                        painter_mugshot.begin(graphic_mugshot)
                                        painter_mugshot.setRenderHints(QtGui.QPainter.RenderHint.Antialiasing | QtGui.QPainter.RenderHint.SmoothPixmapTransform, False)
                                        painter_mugshot.setCompositionMode(QtGui.QPainter.CompositionMode.CompositionMode_Source)
                                        if not "ZXA" in self.rom.name.decode():
                                            mughsot_index -= 1
                                        img = lib.datconv.binToQt(
                                            mugshot_obj.getGraphic(mughsot_index),
                                            mugshot_obj.getPalette(mughsot_index),
                                            lib.datconv.CompressionAlgorithmEnum.EIGHTBPP,
                                            MUGSHOT_WIDTH_TILES, MUGSHOT_HEIGHT_TILES).mirrored(placement_right, False)
                                        painter_mugshot.drawImage(
                                            0,
                                            0,
                                            img
                                        )
                                        painter_mugshot.end()
                                elif sp_command_name == get_sp_command_name(0xf8, None): # name
                                    painter_name = QtGui.QPainter()
                                    painter_name.begin(graphic_name)
                                    painter_name.setRenderHints(QtGui.QPainter.RenderHint.Antialiasing | QtGui.QPainter.RenderHint.SmoothPixmapTransform, False)
                                    painter_name.setCompositionMode(QtGui.QPainter.CompositionMode.CompositionMode_Source)
                                    name_len = draw_name(sp_command_arg)
                                    painter_name.end()
                                elif sp_command_name == get_sp_command_name(0xf1, None): # color
                                    color_index = sp_command_arg
                                elif sp_command_name == get_sp_command_name(0xf2, None): # placement
                                    if sp_command_arg in [0,1]:
                                        placement_bottom = bool(sp_command_arg == 1)
                                    elif sp_command_arg in [2,3]:
                                        placement_right = bool(sp_command_arg == 3)
                                elif sp_command_name == get_sp_command_name(0xf6, None): # two choices
                                    choice_cursor = 1
                        else: # draw char
                            #print(draw_index)
                            chr_index = self.file_content_text.charmap.dict_unicode_to_byte[c][0]
                            if len(self.file_content_text.charmap.dict_unicode_to_byte[c]) > 1:
                                chr_index += self.file_content_text.charmap.dict_unicode_to_byte[c][1]
                            draw_char(chr_index, draw_index)
                            draw_index += 1
                    if choice_cursor is not None:
                        while choice_cursor < 3: # draw all possible cursor positions
                            draw_char(sum(self.file_content_text.charmap.dict_unicode_to_byte["⯈"]), 0, choice_cursor)
                            choice_cursor += 1
                    painter_text.end()
                    if not "ZXA" in self.rom.name.decode():
                        draw_box_ZX()
                    else:
                        draw_box_ZXA()
                    painter_box.end()
                item_text = self.gfx_view_dialogue.scene().addPixmap(graphic_text)
                item_text.setPos(8 if placement_right or not is_mugshot else MUGSHOT_WIDTH_TILES*8+8*2, 8)
                if is_mugshot:
                    item_mugshot = self.gfx_view_dialogue.scene().addPixmap(graphic_mugshot)
                    item_name = self.gfx_view_dialogue.scene().addPixmap(graphic_name)
                    item_name.setPos(item_text.pos().x(), 0)
                    item_mugshot.setPos(box_width+8*2 if placement_right else 8, 0)
                item_box = self.gfx_view_dialogue.scene().addPixmap(graphic_box)
                self.gfx_view_dialogue.fitInView2()
            except Exception as e: # text was edited in a way that cannot be parsed yet
                raise e


    def OAM_updateItemGFX(self, obj_index: int, oamsec:lib.oam.OAMSection=None, frameIndex:int=None, gfxsec:lib.graphic.GraphicSection=None, objs:list[lib.oam.Object]=None, item: lib.widget.OAMObjectItem|None=None, palette:list[int]=None):
        # creates and returns an item if none specified
        args_auto = [oamsec, frameIndex, gfxsec, objs]
        if args_auto.count(None) == len(args_auto):
            # by default, will use self.fileEdited if no info specified
            oamsec = self.fileEdited_object.oamsec
            frameIndex = self.fileEdited_object.frameIndex
            gfxsec = self.fileEdited_object.gfxsec
            objs = self.fileEdited_object.objs
        elif None in args_auto:
            raise TypeError("Only some arguments are defined")
        frame = oamsec.frameTable[frameIndex]
        gfxheader_index = frame[2]
        if len(gfxsec.graphicHeaders) <= 0:
            print("no graphics in section!")
            return
        if gfxheader_index >= len(gfxsec.graphicHeaders):
            print(f"Graphic Header at index {gfxheader_index} of Graphic Section does not exist!")
            return
        gfxheader = gfxsec.graphicHeaders[gfxheader_index]
        # in 4bpp, oam tile id * indexingFactor = vram tile id
        # in 8bpp, oam tile id * indexingFactor // 2 = vram tile id
        indexingFactor = 1 # I guess this is changed based on the size of assembled gfx
        obj: lib.oam.Object = objs[obj_index]

        if item != None:
            obj.tileId = self.field_objTileId.value()
            obj.tileId_add = self.field_objTileId.value() & 0x300
            obj.flip_h = self.checkbox_objFlipH.isChecked()
            obj.flip_v = self.checkbox_objFlipV.isChecked()
            if isinstance(obj, lib.oam.Object3D):
                obj.heightIndex = self.slider_obj3DHeightIndex.sl.value()
                obj.tile_width_index = self.slider_obj3DTileWidth.sl.value()
            else:
                obj.sizeIndex = self.slider_objSizeIndex.sl.value()
                obj.shape = self.buttonGroup_oam_objShape.checkedId()
            obj.x = self.field_objX.value()
            obj.y = self.field_objY.value()
        if gfxheader.oam_tile_indexing == 0:
            indexingFactor = 1
        elif gfxheader.oam_tile_indexing == 0x18:
            indexingFactor = 4
        else:
            print(f"unhandled tile indexing mode: {gfxheader.oam_tile_indexing:02X}")
        if gfxsec.graphicHeader_size == 0x14:
            pal = gfxsec.getPalette(gfxheader_index)
        else:
            #print("palette changed")
            #print(oamsec.paletteTable_count, oamsec.paletteTable_shift)
            if len(oamsec.header_items) == 4:
                pal = oamsec.paletteTable[0]
            else: # palette may be handled dynamically in RAM
                pal = self.GFX_PALETTES[2]
                if "ZX" in self.rom.name.decode():
                    if self.gamedat.arm9Addrs["player palettes"] == 0:
                        print("Player palette could not be loaded because the ARM9 address for this game is missing.")
                        return
                    index = None
                    # roughly align the palettes with the entries
                    if not "ZXA" in self.rom.name.decode() and self.dropdown_oam_entry.currentIndex() in range(342, 400):
                        arm9_bin = self.arm9_decompressed.save()
                        index = 0x10 # todo: figure out how those indexes are really determined
                        if self.dropdown_oam_entry.currentIndex() >= 384:
                            index += self.dropdown_oam_entry.currentIndex() - 384
                    elif self.dropdown_oam_entry.currentIndex() in range(368, 406):
                        arm9_bin = self.arm9_decompressed.save()
                        index = 0x1A
                        if self.dropdown_oam_entry.currentIndex() >= 384:
                            if self.dropdown_oam_entry.currentIndex() in range(384, 388):
                                index += (self.dropdown_oam_entry.currentIndex() - 384) // 2
                            else:
                                index += self.dropdown_oam_entry.currentIndex() - 384 - 2
                    if index is not None:
                        pal_offs = self.gamedat.arm9Addrs["player palettes"] + 0x20*index
                        pal = lib.datconv.BGR15_to_ARGB32(arm9_bin[pal_offs:pal_offs+0x20])
                else:
                    print(f"palette ram (?): 0x{gfxheader.ram_palette_offset:04X}")
        if palette is not None:
            for i, color in enumerate(palette):
                if color is None: continue
                pal[i] = color
        tileId = gfxheader.oam_tile_offset + obj.tileId
        # multiply oam tile id by indexingFactor(relative to 4bpp) and 4bpp tile size to get vram tile id
        gfxOffset = int(tileId*indexingFactor*32) # 8*8pixels*4bpp/8bits = 32bytes
        #print(f"offset: {gfxOffset:04X}")
        #print(f"tile {tileId:02X}")
        depth = 4 # actual depth that will be used to render
        if gfxsec.graphicHeader_size == 0x14:
            depth = gfxsec.graphicHeaders[0].depth//2
        else:
            print("depth unknown", gfxheader.data.hex(), gfxsec.offset_start)
        depth_obj = lib.datconv.CompressionAlgorithmEnum.FOURBPP
        for member in lib.datconv.CompressionAlgorithmEnum:
            if member.depth == depth:
                depth_obj = member
        try: #gfxOffset+img_current.gfx_size
            if isinstance(obj, lib.oam.Object3D):
                obj_img = lib.datconv.binToQt(gfxsec.getGraphic(gfxheader_index, gfxOffset), pal,
                    depth_obj,
                    1,
                    obj.getHeight(), obj.getTileWidth()
                )
            else:
                obj_img = lib.datconv.binToQt(gfxsec.getGraphic(gfxheader_index, gfxOffset), pal,
                    depth_obj,
                    obj.getWidth(),
                    obj.getHeight()
                )
        except AssertionError:
            print(f"invalid object properties detected in object {obj_index}!")
            return
        colorTable = obj_img.colorTable()
        if len(colorTable) <= 0:
            print("empty palette!")
            return
        colorTable[0] -= 0xff000000 # remove alpha from first color
        obj_img.setColorTable(colorTable)
        if item == None:
            obj_item = lib.widget.OAMObjectItem(QtGui.QPixmap.fromImage(obj_img), id=obj_index, editable=(self.tabs_oam.currentWidget()==self.page_oam_frames))
        else:
            obj_item = item
            obj_item.setPixmap(QtGui.QPixmap.fromImage(obj_img))
        obj_item.setPixmap(
            obj_item.pixmap().transformed(QtGui.QTransform().scale(-1 if obj.flip_h else 1,-1 if obj.flip_v else 1))
        )
        obj_item.setPos(obj.x, obj.y)
        obj_item.setZValue(-obj_item.obj_id)
        if item == None:
            return obj_item
        
    def OAM_processFrame(self, oamsec:lib.oam.OAMSection|list[str,int], frameIndex:int, gfxsec:lib.graphic.GraphicSection=None, palette:list[int]=None):
        """
        oamsec: The object containing data about a specific entry of an OAM file OR a list containing that file's name as well as the entry index.\n
        frameIndex: An integer used as the index of the oamsec's frameTable to fetch data from.\n
        gfxsec: The object containing the entry's graphics; Can be initialized automatically based on oamsec or fileEdited_object.\n
        palette: A list of ints representing each argb32 color of a palette to load, overwriting the intended palette; None can be used to keep the original color.
        """
        if isinstance(oamsec, list): # file name, entry index
            oamfile = lib.oam.File(self.rom.getFileByName(oamsec[0]))
            if gfxsec is None:
                auxfile = lib.graphic.File(self.rom.getFileByName(oamsec[0].replace("dat", "fnt")))
                gfxsec = lib.graphic.GraphicSection.fromParent(auxfile, oamsec[1])
            oamsec = lib.oam.OAMSection(oamfile, oamsec[1])
        frame = oamsec.frameTable[frameIndex] # ptr, count, gfxsec id
        obj_offset_base = oamsec.frameTable_offset + frame[0]
        is3D = False
        objs = []
        try:
            if frameIndex < len(oamsec.frameTable)-1:
                #print(frame[0]+frame[1]*0x06, "vs", oamsec.frameTable[frameIndex+1][0])
                assert frame[0]+frame[1]*0x06 == oamsec.frameTable[frameIndex+1][0]
            else:
                obj_offset_end = obj_offset_base + frame[1]*0x06
                #print(oamsec.data[obj_offset_end:oamsec.header_items[1]].hex())
                #print(obj_offset_end, "vs", oamsec.header_items[1])
                assert obj_offset_end <= oamsec.header_items[1]
            is3D = True
            print("3D objects detected")
        except AssertionError:
            pass
        obj_list = []
        for i in range(frame[1]):
            if i >= 128:
                print("Object limit reached! Proceed at your own risk!")
                break
            self.dropdown_oam_obj.addItem(f"object {i}")
            if is3D:
                obj_offset = obj_offset_base + i*0x06
                objs.append(lib.oam.Object3D(oamsec.data[obj_offset:obj_offset+0x06]))
            else:
                obj_offset = obj_offset_base + i*0x04
                objs.append(lib.oam.Object(oamsec.data[obj_offset:obj_offset+0x04]))
            obj_item = self.OAM_updateItemGFX(
                i,
                oamsec,
                frameIndex,
                gfxsec,
                objs,
                palette=palette
            )
            if obj_item == None:
                print("Load aborted. Proceed at your own risk!")
                break
            obj_list.append(obj_item)
        result = {"objs":objs, "items":obj_list, "is3D":is3D}
        return result
        
    def OAM_playAnimFrame(self):
        if self.fileDisplayState != "OAM" or self.fileEdited_object is None: # prevents crash when loading another file or refreshing
            self.button_oam_animPlay.autoPause()
            return
        anim: lib.oam.Animation = self.fileEdited_object.oamsec_anim
        frame_index = self.dropdown_oam_animFrame.currentIndex()
        frame = anim.frames[frame_index]
        duration = frame[1]
        if frame_index > 0 and duration == 0:
            duration = 0xFF
        if self.button_oam_animPlay.counter >= duration:
            #print(f"{self.button_oam_animPlay.counter} vs {duration}")
            self.button_oam_animPlay.counter = 0
            if frame_index < self.dropdown_oam_animFrame.count()-1:
                self.dropdown_oam_animFrame.setCurrentIndex(frame_index+1)
            else:
                if self.checkbox_oam_animLoop.isChecked():
                    self.dropdown_oam_animFrame.setCurrentIndex(self.field_oam_animLoopStart.value())
                else: # pause anim
                    self.button_oam_animPlay.autoPause()

    def setPalette(self, palette: list[int], skip:int=0):
        #for i in range(self.dropdown_gfx_depth.count()): # re-enable depth options
        #    self.dropdown_gfx_depth.model().item(i).setEnabled(True)
        new_pal = palette.copy()
        if new_pal == []:
            print("empty palette!")
            if not self.gfx_palette in self.GFX_PALETTES:
                self.setPalette(self.GFX_PALETTES[0])
            return
        try:
            self.dropdown_gfx_palette.setCurrentIndex(self.GFX_PALETTES.index(palette)) # if setPalette wasn't called by the dropdown itself
        except ValueError:
            self.dropdown_gfx_palette.setCurrentIndex(-1) # dynamically generated palette
        self.gfx_palette = new_pal
        self.file_content_gfx.pen.setColor(0x00010101) # set to first color
        for i in range(256):
            button_palettepick: lib.widget.HoldButton = getattr(self, f"button_palettepick_{i}")
            if i < len(self.gfx_palette) and i >= skip:
                button_palettepick.setStyleSheet(f"background-color: #{self.gfx_palette[i]:08x}; color: white;")
            else:
                button_palettepick.setStyleSheet(f"background-color: white; color: white;") # fill missing colors with NaN white

    def colorpickCall(self, color_index: int, press=None, hold=None):
        #print(color_index)
        button: lib.widget.HoldButton = getattr(self, f"button_palettepick_{color_index}")
        stylesheet = button.styleSheet()
        depth = list(lib.datconv.CompressionAlgorithmEnum)[self.dropdown_gfx_depth.currentIndex()].depth
        if hold:
            dialog = QtWidgets.QColorDialog(self)
            dialog.setOptions(QtWidgets.QColorDialog.ColorDialogOption.DontUseNativeDialog)
            if stylesheet.find("#") != -1:
                color = stylesheet[stylesheet.find("#")+1:stylesheet.find(";")]
                dialog.setCurrentColor(int(color, 16))
                dialog.exec()
                if dialog.selectedColor().isValid():
                    self.gfx_palette[color_index] = dialog.selectedColor().rgba()
                    button.setStyleSheet(f"background-color: #{self.gfx_palette[color_index]:08X}; color: white;")
                    if self.dropdown_gfx_palette.currentIndex() == -1:
                        self.button_file_save.setEnabled(True)
                    self.treeCall() # update gfx colors
        if press:
            #print(button.styleSheet())
            if color_index < 2**depth:
                self.file_content_gfx.pen.setColor(0xff000000 + color_index * 0x00010101)#int(button.styleSheet()[button.styleSheet().find(":")+3:button.styleSheet().find(";")], 16))
            elif color_index < len(self.gfx_palette): # outside of first subpalette range, but is an existing color in palette
                color_index2 = color_index//(2**depth)*(2**depth)
                new_pal = self.gfx_palette.copy() # copy to another var to facilitate color swap
                new_pal[:2**depth] = self.gfx_palette[color_index2:color_index2+(2**depth)] # switch up colors between selected subpalette and 1st subpalette
                new_pal[color_index2:color_index2+(2**depth)] = self.gfx_palette[:2**depth]
                self.gfx_palette = new_pal
                self.file_content_gfx.pen.setColor(0xff000000 + color_index%(2**depth) * 0x00010101) # set to first color
                for i in range(2**depth): # change affected buttons (primary)
                    button_palettepick: lib.widget.HoldButton = getattr(self, f"button_palettepick_{i}")
                    button_palettepick.setStyleSheet(f"background-color: #{self.gfx_palette[i]:08x}; color: white;")
                for i in range(color_index2, color_index2+2**depth): # change affected buttons (selected)
                    button_palettepick: lib.widget.HoldButton = getattr(self, f"button_palettepick_{i}")
                    button_palettepick.setStyleSheet(f"background-color: #{self.gfx_palette[i]:08x}; color: white;")
                self.treeCall()
                    
    def saveSDATs(self):
        for sdat in self.sdats:
            try:
                self.rom.files[sdat.fileID] = sdat.save()
            except Exception as e:
                print(e)
                QtWidgets.QMessageBox.warning(
                    self,
                    f"Failed to save SDAT with ID {sdat.fileID}",
                    "There is likely a problem with a parsed SSAR having empty entries.\nTo fix: do not interact with those SSARs."
                )

    def saveToFile(self, name):
        self.saveSDATs()
        self.rom.saveToFile(name)
    
    def saveCall(self): #Save to external ROM
        save_buttons = [self.button_file_save, self.button_level_save, self.button_dialogueNames_save, self.button_patches_apply]
        if any(b.isEnabled() for b in save_buttons):
            if QtWidgets.QMessageBox.warning(
                self,
                "Unsaved Changes",
                f"Looks like you are trying to save your ROM to disk despite not having saved all your modifications.\nIgnore unsaved changes and proceed?\n\nButtons reporting unsaved changes:\n{[b.text() for b in save_buttons if b.isEnabled()]}",
                QtWidgets.QMessageBox.StandardButton.Ignore | QtWidgets.QMessageBox.StandardButton.Cancel
            ) == QtWidgets.QMessageBox.StandardButton.Cancel:
                return # abort save
        dialog = QtWidgets.QFileDialog(
                self,
                "Save ROM",
                self.romToEdit_path,
                "NDS Files (*.nds *.srl);; All Files (*)",
                options=QtWidgets.QFileDialog.Option.DontUseNativeDialog,
                )
        dialog.setAcceptMode(dialog.AcceptMode.AcceptSave)
        dialog.setDefaultSuffix(self.romToEdit_ext)
        dialog.setLabelText(QtWidgets.QFileDialog.DialogLabel.Accept, "Save")
        dialog.setLabelText(QtWidgets.QFileDialog.DialogLabel.FileName, "Hack name:")
        if dialog.exec(): # if you saved a file
            romName = dialog.selectedFiles()[0]
            print(romName)
            self.saveToFile(romName)
            print("ROM modifs saved!")
            # allow user to choose whether or not they want to reload fat
            reload_dialog = QtWidgets.QMessageBox()
            reload_dialog.setWindowTitle("Mega Man ZX Editor - Reload from saved ROM")
            reload_dialog.setWindowIcon(QtGui.QIcon(PATH_ROOT + 'icons/question'))
            reload_dialog.setText("Now that the ROM is saved, the FAT may have changed.\n Reload ROM from this file to fetch accurate file addresses?")
            reload_dialog.setStandardButtons(reload_dialog.StandardButton.Yes | reload_dialog.StandardButton.No)
            if reload_dialog.exec() == reload_dialog.StandardButton.Yes:
                self.loadROM(romName)

    def testCall(self, isQuick=True):
        #print("isQuick: " + str(isQuick))
        if isQuick == False:
            dialog_playtest = QtWidgets.QDialog(self)
            dialog_playtest.setWindowTitle("Playtest Options")
            dialog_playtest.resize(500, 500)
            dialog_playtest.setLayout(QtWidgets.QGridLayout())
            # Test options; arm 9 at 0x00004000; starting pos x=00A00D00 y=FF6F0400
            input_address = QtWidgets.QLineEdit(dialog_playtest)
            input_address.setPlaceholderText("insert test patch adress")
            input_value = QtWidgets.QLineEdit(dialog_playtest)
            input_value.setPlaceholderText("insert test patch data")

            button_play = QtWidgets.QPushButton("Play", dialog_playtest)
            button_play.move(dialog_playtest.width() - 100, dialog_playtest.height() - 50)
            button_play.pressed.connect(lambda: dialog_playtest.close())
            button_play.pressed.connect(lambda: dialog_playtest.setResult(1))
            dialog_playtest.layout().addWidget(input_address)
            dialog_playtest.layout().addWidget(input_value)
            dialog_playtest.layout().addWidget(button_play)
            dialog_playtest.exec()
        if not os.path.exists("temp"):
                os.mkdir("temp")
        self.saveToFile(self.temp_path)# Create temporary ROM to playtest
        if 'dialog_playtest' in locals() and dialog_playtest.result():
            with open(self.temp_path, "r+b") as f:
                    if input_address.text() != "":
                        try:
                            address = lib.datconv.strToNum(input_address.text(), self.displayBase)
                            value = lib.datconv.strSetAlnum(input_value.text(), 16, True)
                            f.seek(address)# get to pos for message
                            value_og = lib.datconv.strSetAlnum(f.read(len(bytes.fromhex(value))).hex(), self.displayBase, self.displayAlphanumeric)
                            print(f"successfully wrote {value_og} => {input_value.text().upper()} to {input_address.text().zfill(8)}")
                            f.seek(address)# get to pos
                            f.write(bytes.fromhex(value))# write data
                        except ValueError as e:
                            QtWidgets.QMessageBox.critical(
                                self,
                                str(e),
                                f"Address input must be numeric and must not go over size {lib.datconv.numToStr(len(self.rom.save()), self.displayBase, self.displayAlphanumeric)}\nValue input must be numeric."
                                )
                            return
        if isQuick or dialog_playtest.result():
            os.startfile(self.temp_path)
            print("game will start in a few seconds")

    def dialogOpenCall(self, dialog_name: str):
        if hasattr(self, dialog_name):
            dialog: QtWidgets.QMainWindow = getattr(self, dialog_name)
            dialog.show()
            dialog.activateWindow()

    def mute_tracks(self, on: bool):
        for button in self.buttons_sdat_track:
            button.setChecked(on)

    def sdatControlCall(self):
        if "Pause" in self.action_playSdat.text():
            lib.sdat.pauseSound()
            self.action_playSdat.setIcon(QtGui.QIcon(PATH_ROOT + 'icons/control'))
            self.action_playSdat.setText("Resume Sound")
        elif "Resume" in self.action_playSdat.text():
            lib.sdat.resumeSound()
            self.action_playSdat.setIcon(QtGui.QIcon(PATH_ROOT + 'icons/control-pause'))
            self.action_playSdat.setText("Pause Sound")
        else:
            self.sdatPlayCall()

    def sdatPlayCall(self):
        if len(self.trees_sdat) == 0: return
        self.action_playSdat.setIcon(QtGui.QIcon(PATH_ROOT + 'icons/control'))
        self.action_playSdat.setText("Play Sound")
        items: list[QtWidgets.QTreeWidgetItem] = self.trees_sdat[self.dropdown_sdat.currentIndex()].selectedItems()
        if len(items) == 0: return
        if items[0].text(0) == "N/A": return
        item_id = int(items[0].text(0))
        snd_type = items[0].text(2)
        if snd_type == "SWAV":
            print("play SWAV")
            snd_data = ndspy.soundArchive.soundWaveArchive.soundWave.SWAV(self.file_fromItem(items[0]).data)
            lib.sdat.playSWAV(snd_data)
        if snd_type == "Note" or snd_type == "Instrument":
            print("play Note")
            # Make a small SSEQ object just to play the note with the right instrument at the desired pitch
            if snd_type == "Instrument":
                item_instrument = items[0]
                note_id = 60
            else:
                item_instrument = items[0].parent()
                note_id = int(items[0].text(0))
            instrument = self.file_fromItem(item_instrument).objects[-1]
            print(instrument)
            bank_id = int(item_instrument.parent().text(0))
            instr_id = int(item_instrument.text(0))
            sseq = ndspy.soundArchive.soundSequence.SSEQ(bankID=bank_id)
            sseq.events = [
                ndspy.soundArchive.soundSequence.InstrumentSwitchSequenceEvent(bank_id, instr_id),
                ndspy.soundArchive.soundSequence.NoteSequenceEvent(note_id, 127, 0),
                ndspy.soundArchive.soundSequence.EndTrackSequenceEvent()
                ]
            lib.sdat.playSSEQ(sseq, self.sdats[self.dropdown_sdat.currentIndex()], self.buttons_sdat_track)
        elif snd_type == "SSEQ":
            print("play SSEQ")
            try:
                sseq = self.sdats[self.dropdown_sdat.currentIndex()].sequences[item_id][1]
                sseq.parse()
                lib.sdat.playSSEQ(sseq, self.sdats[self.dropdown_sdat.currentIndex()], self.buttons_sdat_track)
            except ValueError, AttributeError:
                QtWidgets.QMessageBox.critical(
                    self,
                    "Load Failed",
                    "Could not load SSEQ because information is missing."
                )
                return
        elif snd_type == "SSARS":
            print("play SSARSequence")
            # pass the SSARS as an SSEQ
            try:
                ssar: ndspy.soundArchive.soundSequenceArchive.SSAR = self.sdats[self.dropdown_sdat.currentIndex()].sequenceArchives[int(items[0].parent().text(0))][1]
                ssars: ndspy.soundArchive.soundSequenceArchive.SSARSequence = ssar.sequences[item_id][1]
                if lib.sdat.ssarsParse(ssar, ssars):
                    lib.sdat.playSSEQ(ssars, self.sdats[self.dropdown_sdat.currentIndex()], self.buttons_sdat_track)
            except (ValueError, AttributeError) as e:
                print(e)
                QtWidgets.QMessageBox.critical(
                    self,
                    "Load Failed",
                    "Could not load SSARS because information is missing."
                )
                return
        elif snd_type == "STRM":
            print("play STRM")
            strm: ndspy.soundArchive.soundStream.STRM = self.sdats[self.dropdown_sdat.currentIndex()].streams[item_id][1]
            lib.sdat.playSTRM(strm, trackButtons=self.buttons_sdat_track)
        elif snd_type == "Channel":
            print("play STRM Channel")
            strm: ndspy.soundArchive.soundStream.STRM = self.sdats[self.dropdown_sdat.currentIndex()].streams[int(items[0].parent().text(0))][1]
            lib.sdat.playSTRM(strm, item_id, trackButtons=self.buttons_sdat_track)
        else: return # Avoid switching to pause icon if not playable
        self.action_playSdat.setIcon(QtGui.QIcon(PATH_ROOT + 'icons/control-pause'))
        self.action_playSdat.setText("Pause Sound")

    def sdatPlotCall(self):
        if len(self.trees_sdat) == 0: return
        items = self.trees_sdat[self.dropdown_sdat.currentIndex()].selectedItems()
        if len(items) == 0: return
        if items[0].text(0) == "N/A": return
        snd_data = None
        if items[0].text(2) == "SWAV":
            swav = ndspy.soundArchive.soundWaveArchive.soundWave.SWAV(self.file_fromItem(items[0]).data)
            snd_data = lib.sdat.loadSWAV(swav).data
        elif items[0].text(2) == "Channel":
            strm: ndspy.soundArchive.soundStream.STRM = self.file_fromItem(items[0].parent()).objects[-1]
            snd_data = bytearray().join(strm.channels[int(items[0].text(0))])
            print(snd_data[:0x10])
        elif items[0].text(2) == "Block":
            strm: ndspy.soundArchive.soundStream.STRM = self.file_fromItem(items[0].parent().parent()).objects[-1]
            snd_data = strm.channels[int(items[0].parent().text(0))][int(items[0].text(0))]
        elif items[0].text(2) == "Note":
            sdat = self.sdats[self.dropdown_sdat.currentIndex()]
            instrument = self.file_fromItem(items[0].parent()).objects[-1]
            bank_id = int(items[0].parent().parent().text(0))
            note_id = int(items[0].text(0))
            sbnk = sdat.banks[bank_id][1]
            swar_list = lib.sdat.get_swar_list(sbnk, sdat)
            sample = lib.sdat.loadInstrument(instrument, swar_list)
            if isinstance(sample, list):
                sample = sample[note_id]
            if sample is not None:
                speed_factor = sample.samplerate/lib.sdat.wav_player.STREAM_SAMPLERATE
                if sample.pitch_change:
                    speed_factor *= 2.0 ** ((note_id-sample.notedef.pitch) / 12.0)
                sample = sample.zoom(speed_factor)
                snd_data = sample.data
        else:
            return
        fig, ax = pyplt.subplots()
        if snd_data is not None:
            ax.plot(snd_data)
        pyplt.show()

    #def codeeditCall(self):
        #self.tree.clearSelection()
        #self.arm9 = ndspy.code.MainCodeFile(w.rom.files[0], 0x00000000)
        #self.file_content_text.setPlainText(str(self.arm9))
        #print("code")

    def treeUpdate(self): # files from filename table (fnt.bin)
        self.tree.setCurrentItem(None)
        items_root: list[QtWidgets.QTreeWidgetItem] = []
        try: # convert NDSPy filenames to QTreeWidgetItems
            if self.rom != None and self.rom.files != []:
                folder_ovlt = QtWidgets.QTreeWidgetItem([f"{0:04}", "ovltable", "Folder"])
                items_root.append(folder_ovlt)
                skip = 0
                for fileID in range(len(self.rom.files)):
                    if fileID < len(self.rom.arm9OverlayTable)//0x20:
                        folder_ovlt.addChild(QtWidgets.QTreeWidgetItem([f"{fileID:04}", f"overlay9_{fileID:04}", "bin"]))
                    else:
                        path = self.rom.filenames.filenameOf(fileID+skip)
                        if path is None:
                            print("path error with", fileID)
                            skip += 1
                            path = self.rom.filenames.filenameOf(fileID+skip)
                        path_list = path.split("/") # to not call the function multiple times
                        fileName = path_list[-1]
                        #print(path, fileName)
                        if not "/" in path: # if in root
                            items_root.append(QtWidgets.QTreeWidgetItem([str(fileID+skip), fileName.split(".")[0], fileName.split(".")[-1]]))
                        else: # if in folder
                            folder_current = self.rom.filenames.subfolder(path_list[0])
                            if not (items_root[-1].text(1) == path_list[0] and items_root[-1].text(0) == str(folder_current.firstID)): # assumes there cannot be root files after folders
                                items_root.append(QtWidgets.QTreeWidgetItem([str(folder_current.firstID), path_list[0], "Folder"]))
                                #print("root folder created at", folder_current.firstID)
                            item_folder_current = items_root[-1]
                            for d in range(1, len(path_list)-1):
                                folder_next = self.rom.filenames.subfolder("/".join(path_list[:d+1]))
                                item_child_current = item_folder_current.child(item_folder_current.childCount()-1)
                                if item_folder_current.childCount() == 0 or not (item_child_current.text(1) == path_list[d] and item_child_current.text(0) == str(folder_next.firstID)):
                                    item_child_current = QtWidgets.QTreeWidgetItem([str(folder_next.firstID), path_list[d], "Folder"])
                                    item_folder_current.addChild(item_child_current)
                                item_folder_current = item_child_current # pass reference for next iteration
                            #print(item_folder_current.text(1), fileID+skip)
                            item_folder_current.addChild(QtWidgets.QTreeWidgetItem([str(fileID+skip), fileName.split(".")[0], fileName.split(".")[-1]])) # add the file
        except Exception as e: # if failed, do nothing
            print("Failed to load filesystem")
            raise e
        self.tree.clear()
        self.tree.addTopLevelItems(items_root)

    def treeArm9Update(self):
        self.tree_arm9.clear()
        #print(self.rom.loadArm9Overlays())
        #item_mainCode = QtWidgets.QTreeWidgetItem([library.dataconverter.StrFromNumber(self.arm9.ramAddress, self.displayBase, self.displayAlphanumeric).zfill(8), "Main Code", "N/A"])
        item_main = QtWidgets.QTreeWidgetItem([
                lib.datconv.numToStr(self.rom.arm9RamAddress, self.displayBase, self.displayAlphanumeric).zfill(8), 
                "main code file", 
                "N/A",
                "N/A"
            ])
        self.tree_arm9.addTopLevelItem(item_main)
        for e in self.arm9_decompressed.sections:
            item_main.addChild(QtWidgets.QTreeWidgetItem([
                lib.datconv.numToStr(e.ramAddress, self.displayBase, self.displayAlphanumeric).zfill(8), 
                str(e).split()[0].removeprefix("<"), 
                str(e.implicit),
                lib.datconv.numToStr(e.bssSize, self.displayBase, self.displayAlphanumeric)
            ]))
        
        #print(arm9.save().hex().find("50D31B02".lower())) 
        #.find("44431902".lower())
        #.find("50D31B02".lower())
        
        self.tree_arm9Ovltable.clear()
        arm9OvlDict = self.rom.loadArm9Overlays()
        for overlayID in arm9OvlDict:
                overlay = arm9OvlDict[overlayID]
                self.tree_arm9Ovltable.addTopLevelItem(QtWidgets.QTreeWidgetItem([
                    str(overlay.fileID).zfill(4), 
                    lib.datconv.numToStr(overlay.ramAddress, self.displayBase, self.displayAlphanumeric).zfill(8), 
                    str(overlay.compressed), 
                    lib.datconv.numToStr(overlay.compressedSize, self.displayBase, self.displayAlphanumeric), 
                    lib.datconv.numToStr(overlay.ramSize, self.displayBase, self.displayAlphanumeric), 
                    lib.datconv.numToStr(overlay.bssSize, self.displayBase, self.displayAlphanumeric), 
                    lib.datconv.numToStr(overlay.staticInitStart, self.displayBase, self.displayAlphanumeric).zfill(8), 
                    lib.datconv.numToStr(overlay.staticInitEnd, self.displayBase, self.displayAlphanumeric).zfill(8), 
                    lib.datconv.numToStr(overlay.flags, self.displayBase, self.displayAlphanumeric), 
                    str(overlay.verifyHash)
                ]))
        self.tree_arm9Ovltable.header().resizeSections(QtWidgets.QHeaderView.ResizeMode.ResizeToContents)

        #self.tree_arm9.addTopLevelItem(item_mainCode)

    def treeArm7Update(self):
        self.tree_arm7.clear()
        arm7 = self.rom.loadArm7()
        item_mainCode = QtWidgets.QTreeWidgetItem([
                lib.datconv.numToStr(arm7.ramAddress, self.displayBase, self.displayAlphanumeric).zfill(8), 
                "main code file", 
                "N/A",
                "N/A"
            ])
        self.tree_arm7.addTopLevelItem(item_mainCode)
        for e in arm7.sections:
            item_mainCode.addChild(QtWidgets.QTreeWidgetItem([
                lib.datconv.strSetAlnum(str(e).split()[2].removeprefix("0x").removesuffix(":"), self.displayBase, self.displayAlphanumeric).zfill(8), 
                str(e).split()[0].removeprefix("<"), 
                str(e.implicit),
                str(e.bssSize)
            ]))

        self.tree_arm7Ovltable.clear()
        arm7OvlDict = self.rom.loadArm7Overlays()
        for overlayID in arm7OvlDict:
                overlay = arm7OvlDict[overlayID]
                self.tree_arm7Ovltable.addTopLevelItem(QtWidgets.QTreeWidgetItem([
                    str(overlay.fileID).zfill(4), 
                    lib.datconv.numToStr(overlay.ramAddress, self.displayBase, self.displayAlphanumeric).zfill(8), 
                    str(overlay.compressed), 
                    lib.datconv.numToStr(overlay.compressedSize, self.displayBase, self.displayAlphanumeric), 
                    lib.datconv.numToStr(overlay.ramSize, self.displayBase, self.displayAlphanumeric), 
                    lib.datconv.numToStr(overlay.bssSize, self.displayBase, self.displayAlphanumeric), 
                    lib.datconv.numToStr(overlay.staticInitStart, self.displayBase, self.displayAlphanumeric).zfill(8), 
                    lib.datconv.numToStr(overlay.staticInitEnd, self.displayBase, self.displayAlphanumeric).zfill(8), 
                    lib.datconv.numToStr(overlay.flags, self.displayBase, self.displayAlphanumeric), 
                    str(overlay.verifyHash)
                ]))
        self.tree_arm7Ovltable.header().resizeSections(QtWidgets.QHeaderView.ResizeMode.ResizeToContents)
    
    TREE_PLACEHOLDER = ["N/A", "Loading...", ""] # placeholder for dynamically loaded items

    def treeSdatUpdate(self):
        #print(str(self.sdats[self.dropdown_sdat.currentIndex()].groups)[:13000])
        #progress = QtWidgets.QProgressBar()
        #progress.setValue(0)
        #progress.show()
        for widget in self.trees_sdat:
            self.page_sdat.layout().removeWidget(widget)
        self.trees_sdat.clear()
        self.dropdown_sdat.clear()
        for i in range(len(self.sdats)):
            self.dropdown_sdat.addItem(f"SDAT {self.sdats[i].fileID:04}")
            tree_sdat = lib.widget.EditorTree(self.page_sdat)
            tree_sdat.setColumnCount(3)
            tree_sdat.setHeaderLabels(["File ID", "Name", "Type"])
            tree_sdat.setContextMenuPolicy(QtCore.Qt.ContextMenuPolicy.CustomContextMenu)
            self.page_sdat.layout().addWidget(tree_sdat)
            setattr(self, f"tree_sdat_{i}", tree_sdat)
            self.trees_sdat.append(getattr(self, f"tree_sdat_{i}"))
        self.dropdown_sdat.setCurrentIndex(0)

        for sdat_i, sdat in enumerate(self.sdats):
            tree_current: lib.widget.EditorTree = getattr(self, f"tree_sdat_{sdat_i}")

            # all sdat sections follow the [(Name, object(data)), ...] format except swar with [(Name, object([object(data), ...])), ...] and groups, which have [(Name, [object(data), ...]), ...]
            item_sseq = QtWidgets.QTreeWidgetItem(["N/A", "Sequenced Music", "SSEQ"]) #SSEQ
            item_ssar = QtWidgets.QTreeWidgetItem(["N/A", "Sequenced Sound Effects", "SSAR"]) #SSAR
            item_sbnk = QtWidgets.QTreeWidgetItem(["N/A", "Sound Banks", "SBNK"]) #SBNK
            item_swar = QtWidgets.QTreeWidgetItem(["N/A", "Sound Waves", "SWAR"]) #SWAR
            item_sseqplayer = QtWidgets.QTreeWidgetItem(["N/A", "Sequence Player", ""]) #plays SSEQ or SSAR
            item_strm = QtWidgets.QTreeWidgetItem(["N/A", "Multi-Channel Stream", "STRM"]) #STRM
            item_strmplayer = QtWidgets.QTreeWidgetItem(["N/A", "Stream Player", ""]) #plays STRM
            item_group = QtWidgets.QTreeWidgetItem(["N/A", "Group", ""])
            item_list = [
                item_sseq,
                item_ssar,
                item_sbnk,
                item_swar,
                item_sseqplayer,
                item_strm,
                item_strmplayer,
                item_group
            ]
            data_list = [
                sdat.sequences,
                sdat.sequenceArchives,
                sdat.banks,
                sdat.waveArchives,
                sdat.sequencePlayers,
                sdat.streams,
                sdat.streamPlayers,
                sdat.groups
            ]
            for category in item_list:
                for section_i, section in enumerate(data_list[item_list.index(category)]):
                    child = QtWidgets.QTreeWidgetItem([str(section_i), section[0], category.text(2)])
                    if isinstance(section[1], type(sdat.sequences[0][1])):
                        subChild = QtWidgets.QTreeWidgetItem(self.TREE_PLACEHOLDER)
                        child.addChild(subChild)
                    if hasattr(section[1], "instruments"): # banks
                        child.setToolTip(0, f"SWAR IDs : {section[1].waveArchiveIDs}")
                        for instrument_i, instrument in enumerate(section[1].instruments):
                            subChild = QtWidgets.QTreeWidgetItem([str(instrument_i), str(instrument), "Instrument"])
                            subChild.addChild(QtWidgets.QTreeWidgetItem(self.TREE_PLACEHOLDER))
                            child.addChild(subChild)
                    if hasattr(section[1], "bankID"):
                        child.setToolTip(0, "bankID: " + str(section[1].bankID))
                    if hasattr(section[1], "sequences"): # sequenceArchives
                        for ssars_i, ssars in enumerate(section[1].sequences): # actually a list with [name, SSARSequence]
                            subChild = QtWidgets.QTreeWidgetItem([str(ssars_i), ssars[0], "SSARS"])
                            subChild.addChild(QtWidgets.QTreeWidgetItem(self.TREE_PLACEHOLDER))
                            subChild.setToolTip(0, "bankID: " + str(ssars[1].bankID))
                            child.addChild(subChild)
                    if hasattr(section[1], "channels"): # streams
                        for ch_i, ch in enumerate(section[1].channels):
                            subChild = QtWidgets.QTreeWidgetItem([str(ch_i), f"{child.text(1)} (Channel {ch_i})", "Channel"])
                            subChild.addChild(QtWidgets.QTreeWidgetItem(self.TREE_PLACEHOLDER))
                            child.addChild(subChild)
                    if hasattr(section[1], "waves"): # waveArchives
                        for wave_i, wave in enumerate(section[1].waves):
                            subChild = QtWidgets.QTreeWidgetItem([str(wave_i), f"{child.text(1)} (Wave {wave_i})", "SWAV"])
                            child.addChild(subChild)
                    category.addChild(child)
                #progress.setValue(progress.value()+ 100//len(item_list))

            tree_current.addTopLevelItems(item_list)
            tree_current.header().resizeSection(1, 250)
            tree_current.itemExpanded.connect(self.treeSdatExpand)
            tree_current.itemActivated.connect(self.treeSdatEdit)
            #progress.setValue(100)
            #progress.close()

    def treeSdatExpand(self, item: QtWidgets.QTreeWidgetItem):
        """Loads tree items on demand when expanding parent item"""
        item_placeholder = item.child(0)
        child_list = []
        if item_placeholder.text(0) == self.TREE_PLACEHOLDER[0] and item_placeholder.text(1) == self.TREE_PLACEHOLDER[1]:
            if item.text(2) == "SSEQ":
                sseq: ndspy.soundArchive.soundSequence.SSEQ = self.file_fromItem(item).objects[-1]
                sseq.parse()
                if sseq.parsed:
                    for event_i, event in enumerate(sseq.events):
                        child = QtWidgets.QTreeWidgetItem([str(event_i), repr(event), "Event"])
                        if isinstance(event, ndspy.soundArchive.soundSequence.BeginTrackSequenceEvent):
                            child.setText(2, "Event (Track)")
                            subChild = QtWidgets.QTreeWidgetItem(self.TREE_PLACEHOLDER)
                            child.addChild(subChild)
                        child_list.append(child)
                else:
                    print(f"unable to parse SSEQ {self.file_fromItem(item).name}")
            elif item.text(2) == "SSARS":
                ssar: ndspy.soundArchive.soundSequenceArchive.SSAR = self.file_fromItem(item.parent()).objects[-1]
                ssars: ndspy.soundArchive.soundSequenceArchive.SSARSequence = self.file_fromItem(item).objects[-1]
                if lib.sdat.ssarsParse(ssar, ssars):
                    events_preview = lib.sdat.get_eventsPreview(ssar.events, ssars.firstEvent)
                    for event_i, event in events_preview:
                        child = QtWidgets.QTreeWidgetItem([str(event_i), repr(event), "Event (Preview)"])
                        if isinstance(event, ndspy.soundArchive.soundSequence.BeginTrackSequenceEvent):
                            child.setText(2, "Event (Track)")
                            subChild = QtWidgets.QTreeWidgetItem(self.TREE_PLACEHOLDER)
                            child.addChild(subChild)
                        child_list.append(child)
                else:
                    QtWidgets.QMessageBox.critical(
                        self,
                        "Load Failed",
                        "Could not load SSARS because parsing failed."
                    )
            elif item.text(2) == "Event (Track)": # to view the list of events from a track's first event
                sseq: ndspy.soundArchive.soundSequence.SSEQ = self.file_fromItem(item.parent()).objects[-1]
                event_track = sseq.events[int(item.text(0))]
                events_preview = lib.sdat.get_eventsPreview(sseq.events, event_track.firstEvent)
                for event_i, event in events_preview: 
                    child = QtWidgets.QTreeWidgetItem([str(event_i), str(event), "Event (Preview)"])
                    child_list.append(child)
            elif item.text(2) == "Instrument":
                sdat = self.sdats[self.dropdown_sdat.currentIndex()]
                sbnk = self.file_fromItem(item.parent()).objects[-1]
                swar_list = lib.sdat.get_swar_list(sbnk, sdat)
                instrument = lib.sdat.loadInstrument(sbnk.instruments[int(item.text(0))], swar_list)
                if isinstance(instrument, list):
                    for pitch in range(128):
                        child = QtWidgets.QTreeWidgetItem([str(pitch), str(instrument[pitch]), "Note"])
                        child.setToolTip(0, ndspy.soundArchive._common.noteName(pitch))
                        child_list.append(child)
                else:
                    for pitch in range(128):
                        child = QtWidgets.QTreeWidgetItem([str(pitch), str(instrument), "Note"])
                        child.setToolTip(0, ndspy.soundArchive._common.noteName(pitch))
                        child_list.append(child)
            elif item.text(2) == "Channel":
                strm: ndspy.soundArchive.soundStream.STRM = self.sdats[self.dropdown_sdat.currentIndex()].streams[int(item.parent().text(0))][1]
                channel = strm.channels[int(item.text(0))]
                for block_i, block in enumerate(channel):
                    child = QtWidgets.QTreeWidgetItem([str(block_i), str(block)[:20]+"...)", "Block"])
                    child_list.append(child)


            item.removeChild(item_placeholder)
            item.addChildren(child_list)

    def treeSdatEdit(self, item: QtWidgets.QTreeWidgetItem, column: int):
        dialog = QtWidgets.QInputDialog(self.dialog_sdat)
        dialog.setWindowTitle("SDAT - Edit Event")
        dialog.setLabelText("Enter an object and its arguments:")
        dialog.setTextValue(item.text(column))
        if column == 1 and "Event" in item.text(2):
            dialog.show() # allow resizing
            dialog.setMinimumWidth(500)
            if dialog.exec():
                try:
                    new_obj = self.parseEventString(dialog.textValue())
                except Exception as e:
                    print("event string parse fail")
                    print(e)
                    return
                fileInfo = self.file_fromItem(item.parent())
                if item.text(2) == "Event":
                        fileInfo.objects[-1].events[int(item.text(0))] = new_obj
                        item.setText(1, repr(new_obj))
                elif item.text(2) == "Event (Preview)" and item.parent().text(2) == "SSARS":
                    fileInfo_parent = self.file_fromItem(item.parent().parent()) #SSAR
                    fileInfo_parent.objects[-1].events[int(item.text(0))] = new_obj
                    fileInfo.objects[-1].events = fileInfo_parent.objects[-1].events
                    item.setText(1, repr(new_obj))

    def parseEventString(self, s:str):
        obj_s = s[:s.find("(")]
        params_s = s[s.find("("):]
        obj = getattr(ndspy.soundArchive.soundSequence, obj_s)
        params = ast.literal_eval(params_s)
        if not isinstance(params, tuple):
            params = (params,)
        return obj(*params)

    def treeCall(self, addr_reset=False, addr_disabled=False):
        #print("Tree")
        #self.clearTasks()
        sender = self.sender()
        #print(self.sender())
        if sender in self.FILEOPEN_WIDGETS:
            self.fileEdited_object = None # change this into a generic file object
        self.file_content_text.setReadOnly(False)
        self.field_address.setDisabled(addr_disabled)
        for widget in self.findChildren(QtWidgets.QWidget):
            if not isinstance(widget, QtWidgets.QButtonGroup):
                widget.blockSignals(True) # prevent treeCall from being executed twice in a row. Reduces lag
        self.treeSubCall(addr_reset)
        if sender in self.FILEOPEN_WIDGETS:
            self.file_editor_show(self.widget_set)
            self.button_file_save.setDisabled(True)
        for widget in self.findChildren(QtWidgets.QWidget):
            widget.blockSignals(False) # prevent treeCall from being executed twice in a row. Reduces lag

    def treeSubCall(self, addr_reset):
        sender = self.sender()
        current_item = self.tree.currentItem()
        self.widget_set = WidgetSets.EMPTY
        if current_item != None:
            current_id = int(current_item.text(0))
            current_name = current_item.text(1)
            try:
                current_path = self.rom.filenames.filenameOf(current_id)
                if current_path is not None:
                    current_path = current_path[:current_path.rindex("/")] + "/"
                else: raise ValueError
            except ValueError:
                current_path = ""
            current_ext  = current_item.text(2)
            if addr_reset:
                self.relative_address = 0
            if sender in self.FILEOPEN_WIDGETS:
                self.fileToEdit_name = str(current_name + "." + current_ext)
                #self.base_address = self.rom.save().index(self.rom.files[current_id]) # find address based on file content. not entirely accurate.
                self.base_address = self.rom_fat[current_id] # load address from a list that already contains the required info to improve performance
                # set text to current ROM address
                #print(self.relative_address)
                self.field_address.setRange(self.base_address, self.base_address+len(self.rom.files[current_id]))
            self.field_address.setValue(self.base_address+self.relative_address)
            if not ".Folder" in self.fileToEdit_name:# if it's a file
                self.label_file_size.setText(f"Size: {lib.datconv.numToStr(len(self.rom.files[current_id]), self.displayBase, self.displayAlphanumeric).zfill(0)} bytes")
                if self.displayConvAction.isChecked():
                    indicator_list = self.gamedat.fileIndicators
                    if self.viewFormatsGroup.checkedAction() == self.viewAdaptAction:
                        self.fileDisplayState = "None"
                        if current_ext == "vx":
                            self.fileDisplayState = "VX"
                        elif current_ext == "sdat":
                            self.fileDisplayState = "Sound"
                        elif current_ext in ["nbfc", "NCGR"]:
                            self.fileDisplayState = "Graphics"
                        elif current_ext == "bin":
                            if any(current_name.startswith(indicator) for indicator in indicator_list["Font"]):
                                self.fileDisplayState = "Font"
                            elif any(current_name.startswith(indicator) for indicator in indicator_list["Dialogue"]):
                                self.fileDisplayState = "Dialogue"
                            elif any(indicator in current_name for indicator in indicator_list["Graphics"]) and current_name.find("_dat") == -1:
                                self.fileDisplayState = "Graphics"
                            elif any(indicator in current_name for indicator in indicator_list["Model"]):
                                self.fileDisplayState = "Model"
                            elif any(indicator.replace("fnt", "dat") in current_name for indicator in indicator_list["Graphics"]):
                                self.fileDisplayState = "OAM"
                            elif any(indicator in current_name for indicator in indicator_list["Palette Animation"]):
                                self.fileDisplayState = "PAnm"
                            elif re.search(r"[a-z][0-9]{2}", current_name): # match naming scheme of tileset files
                                self.fileDisplayState = "Level"
                    else:
                        self.fileDisplayState = self.viewFormatsGroup.checkedAction().text().replace("&", "")

                    self.file_content_text.setLineWrapMode(lib.widget.LongTextEdit.LineWrapMode.WidgetWidth)
                    try:
                        self.widget_set = WidgetSets[self.fileDisplayState.upper()]
                    except KeyError:
                        pass # remain EMPTY
                    if self.fileDisplayState == "Dialogue":
                        if sender in self.FILEOPEN_WIDGETS:
                            #dialogue_lang = current_name.split("_")[-1][:2] # get the two letters that indicate language
                            dialogue_charmap = current_name.split("_")[2][:2] # get the two letters that indicate charmap
                            try:
                                self.file_content_text.charmap = self.gamedat.charmaps[dialogue_charmap]
                            except KeyError:
                                self.file_content_text.charmap = lib.dialogue.CharMap()
                            self.dropdown_textindex.setEnabled(True)
                            self.dropdown_textindex.clear()
                            try:
                                self.fileEdited_object = lib.dialogue.DialogueFile(self.rom.files[current_id], self.file_content_text.charmap)
                            except AssertionError: # forcing text view on non-text file = simple conversion mode
                                self.file_content_text.setEnabled(True)
                                self.dropdown_textindex.setDisabled(True)
                                self.fileEdited_object = lib.dialogue.DialogueFile.binToText(self.rom.files[current_id][self.relative_address:self.relative_address+0x1FFF], self.file_content_text.charmap)
                                self.file_content_text.setPlainText(self.fileEdited_object)
                                return
                            for i in range(len(self.fileEdited_object.text_list)):
                                self.dropdown_textindex.addItem(f"message {i}")
                            self.dropdown_textindex.previousIndex = self.dropdown_textindex.currentIndex()
                        elif self.dropdown_textindex.isEnabled(): # when text index changed
                            #print(f"index = {self.dropdown_textindex.currentIndex()} prev = {self.dropdown_textindex.previousIndex}")
                            if self.button_file_save.isEnabled(): # if content was modified
                                self.fileEdited_object.text_list[self.dropdown_textindex.previousIndex] = self.file_content_text.toPlainText() # keep changes to text on previous index
                                self.dropdown_textindex.previousIndex = self.dropdown_textindex.currentIndex()
                        else: # simple conversion mode during address change
                            self.fileEdited_object = lib.dialogue.DialogueFile.binToText(self.rom.files[current_id][self.relative_address:self.relative_address+0x1FFF], self.file_content_text.charmap)
                            self.file_content_text.setPlainText(self.fileEdited_object)
                            return
                        textIndex = self.dropdown_textindex.currentIndex()

                        if self.fileEdited_object.text_list != []:
                            self.relative_address = self.fileEdited_object.textAddress_list[textIndex]
                            self.field_address.setValue(self.base_address+self.relative_address)
                            self.field_address.setDisabled(True)
                            self.file_content_text.setPlainText(self.fileEdited_object.text_list[textIndex])
                        else:
                            self.file_content_text.setPlainText("")
                            self.file_content_text.setReadOnly(True)
                    elif self.fileDisplayState == "Graphics":
                        if sender in self.FILEOPEN_WIDGETS:
                            self.layout_colorpick.rearrange(16, 16)
                            # reset from viewing font
                            self.tile_width = self.field_tile_width.value()
                            self.tile_height = self.field_tile_height.value()
                            if any(indicator in current_name for indicator in indicator_list["Mugshot"]): # for convenience
                                self.tiles_per_column = MUGSHOT_HEIGHT_TILES
                                self.tiles_per_row = MUGSHOT_WIDTH_TILES
                                self.field_tiles_per_column.setValue(self.tiles_per_column)
                                self.field_tiles_per_row.setValue(self.tiles_per_row)
                            elif "dm" in current_name:
                                self.tiles_per_row = 0x20
                                self.field_tiles_per_row.setValue(self.tiles_per_row)
                                self.dropdown_gfx_depth.setCurrentIndex(2)
                                self.setPalette(self.GFX_PALETTES[3])
                            if current_ext == "nbfc":
                                try:
                                    pal = self.rom.getFileByName(current_path+current_name+".nbfp")
                                    self.setPalette(lib.datconv.BGR15_to_ARGB32(pal))
                                except:
                                    pass
                            self.dropdown_gfx_index.clear()
                            self.dropdown_gfx_subindex.clear()
                            try: # obj_fnt.bin
                                self.fileEdited_object = lib.graphic.File(self.rom.files[current_id])
                                for i in range(len(self.fileEdited_object.address_list)):
                                    self.dropdown_gfx_index.addItem(f"entry {i}")
                                self.dropdown_gfx_index.setCurrentIndex(0)
                            except AssertionError:
                                try: # face.bin and some other files
                                    self.fileEdited_object = lib.graphic.GraphicSection(self.rom.files[current_id])
                                except AssertionError:
                                    print("failed to load graphic entry table!")
                                    self.fileEdited_object = None
                        if self.fileEdited_object != None:
                            self.file_content_gfx.resetScene()
                            self.button_file_save.setDisabled(True)
                            self.dropdown_gfx_depth.setDisabled(True)
                            self.field_address.setDisabled(True)
                            self.dropdown_gfx_palette.setDisabled(True)
                            self.field_tile_height.setDisabled(True)
                            self.field_tile_width.setDisabled(True)
                            self.field_tiles_per_row.setDisabled(True)
                            self.field_tiles_per_column.setDisabled(True)
                            if isinstance(self.fileEdited_object, lib.graphic.File):
                                try:
                                    gfxsec = lib.graphic.GraphicSection.fromParent(self.fileEdited_object, self.dropdown_gfx_index.currentIndex())
                                except AssertionError:
                                    print(f"failed to load graphic section at index {self.dropdown_gfx_index.currentIndex()}!")
                                    self.dropdown_gfx_subindex.clear()
                                    return
                            elif isinstance(self.fileEdited_object, lib.graphic.GraphicSection):
                                gfxsec = self.fileEdited_object
                            if sender == self.dropdown_gfx_index or sender in self.FILEOPEN_WIDGETS: # if graphic section changed, reload header list
                                self.dropdown_gfx_subindex.clear()
                                for i in range(gfxsec.entryCount):
                                    self.dropdown_gfx_subindex.addItem(f"image {i}")
                                self.dropdown_gfx_subindex.setCurrentIndex(0)
                            if self.dropdown_gfx_subindex.count() > 0:
                                if sender == self.dropdown_gfx_index or sender == self.dropdown_gfx_subindex or sender in self.FILEOPEN_WIDGETS or sender == self.checkbox_depthUpdate:
                                    header_index = self.dropdown_gfx_subindex.currentIndex()
                                    gfx_current = gfxsec.graphicHeaders[header_index]
                                    if self.checkbox_depthUpdate.isChecked() and gfxsec.graphicHeader_size == 0x14:
                                        if gfx_current.depth//2 == 4:
                                            self.dropdown_gfx_depth.setCurrentIndex(1)
                                            if gfxsec.graphicHeader_size == 0x14 and gfx_current.unk13 & 0x0f:
                                                print("wrong depth guess(?)")
                                        elif gfx_current.depth//2 == 8:
                                            self.dropdown_gfx_depth.setCurrentIndex(2)
                                        else: # this should now be impossible
                                            print(f"unrecognized depth {gfx_current.depth}")
                                            self.dropdown_gfx_depth.setCurrentIndex(1)
                                    gfxOffset = gfx_current.offset_start + gfx_current.gfx_offset
                                    gfxSize = gfx_current.gfx_size
                                    self.relative_address = gfxOffset
                                    self.field_address.setRange(self.base_address+gfxOffset, self.base_address + gfxOffset+gfxSize)
                                    self.field_address.setValue(self.base_address+self.relative_address)
                                    if gfxSize <= 0:
                                        print("There is no image to load.")
                                        return
                                    print(f"{gfxsec.entryCount} sub-entrie(s)")
                                    print(f"size: {gfxSize:02X}")
                                    if hasattr(gfx_current, "oam_tile_indexing"):
                                        print(f"oam_tile_indexing: {gfx_current.oam_tile_indexing:02X}")
                                    if hasattr(gfx_current, "oam_tile_offset"):
                                        print(f"oam tile offset: {gfx_current.oam_tile_offset:02X}")
                                    if hasattr(gfx_current, "unk08"):
                                        print(f"unk08: {gfx_current.unk08:02X}")
                                    if hasattr(gfx_current, "unk09"):
                                        print(f"unk09: {gfx_current.unk09:02X}")
                                    if gfxsec.graphicHeader_size == 0x14:
                                        print(f"unk13 & 0F: {gfx_current.unk13 & 0x0f:02X}")
                                    self.setPalette(gfxsec.getPalette(header_index), gfx_current.getPaletteSkip())
                            else:
                                print(f"{gfxsec.entryCount} graphic sub-entries!")
                                #print(f"data: {gfxsec.data.hex()}")

                        depth_obj = list(lib.datconv.CompressionAlgorithmEnum)[self.dropdown_gfx_depth.currentIndex()]
                        #print(self.dropdown_gfx_depth.currentText()[:1] + " bpp graphics")
                        # since the pen is in grayscale, we can use r, g or b as color index
                        if self.file_content_gfx.pen.color().blue() >= 2**depth_obj.depth: # if color out of range
                            self.file_content_gfx.pen.setColor(0x00010101) # set to first color
                        tile_size = int((self.tile_width*self.tile_height)*depth_obj.depth/8)
                        view_size = tile_size*self.tiles_per_row*self.tiles_per_column
                        gfx_viewed = self.rom.files[current_id][self.relative_address:max(self.field_address.maximum()-self.base_address,self.relative_address+view_size)]
                        if len(gfx_viewed) > 0:
                            try:
                                gfx_viewed = ndspy.lz10.decompress(gfx_viewed)
                                print("this image is compressed")
                            except Exception:
                                pass
                        else:
                            print("no graphic data to process! This address is most likely invalid.")
                            return
                        self.draw_tilesQImage_fromBytes(self.file_content_gfx,
                                                   gfx_viewed,
                                                   algorithm=depth_obj,
                                                   grid=True)
                        if sender == self.dropdown_gfx_index or sender == self.dropdown_gfx_subindex:
                            self.file_content_gfx.fitInView2()
                        self.dropdown_gfx_depth.setDisabled(False)
                        self.field_address.setDisabled(False)
                        self.dropdown_gfx_palette.setDisabled(False)
                        self.field_tile_height.setDisabled(False)
                        self.field_tile_width.setDisabled(False)
                        self.field_tiles_per_row.setDisabled(False)
                        self.field_tiles_per_column.setDisabled(False)
                    elif self.fileDisplayState == "OAM":
                        if sender in self.FILEOPEN_WIDGETS:
                            self.field_address.setDisabled(True)
                            self.fileEdited_object = lib.oam.File(self.rom.files[current_id])
                            self.fileEdited_object.auxfile = lib.graphic.File(self.rom.getFileByName(current_path+current_name.replace("dat", "fnt")+".bin"))
                            self.fileEdited_object.objs = []
                            self.dropdown_oam_entry.clear()
                            for i in range(self.fileEdited_object.entryCount):
                                self.dropdown_oam_entry.addItem(f"entry {i}")
                            self.dropdown_oam_entry.setCurrentIndex(0)
                        #print(f"{:02X}")
                        #print(oamsec.data[oamsec.frameTable_offset:oamsec.frameTable_offset+0x04].hex())
                        if sender in [self.dropdown_oam_entry, *self.FILEOPEN_WIDGETS]:
                            self.fileEdited_object.oamsec = lib.oam.OAMSection(
                                self.fileEdited_object,
                                self.dropdown_oam_entry.currentIndex() if self.dropdown_oam_entry.currentIndex() != -1 else 0
                            )
                            self.fileEdited_object.gfxsec = lib.graphic.GraphicSection.fromParent(
                                self.fileEdited_object.auxfile,
                                self.dropdown_oam_entry.currentIndex() if self.dropdown_oam_entry.currentIndex() != -1 else 0
                            )
                            print(f"offset: {self.fileEdited_object.oamsec.offset_start:02X}")
                            print(f"header items: {[f"{header_item:02X}" for header_item in self.fileEdited_object.oamsec.header_items]}")

                            self.dropdown_oam_anim.clear()
                            for i in range(len(self.fileEdited_object.oamsec.animTable)):
                                self.dropdown_oam_anim.addItem(f"animation {i}")
                            self.dropdown_oam_anim.setCurrentIndex(0)

                            self.dropdown_oam_objFrame.clear()
                            if len(self.fileEdited_object.oamsec.frameTable) > 0:
                                for i in range(len(self.fileEdited_object.oamsec.frameTable)):
                                    self.dropdown_oam_objFrame.addItem(f"frame {i}")
                                self.dropdown_oam_objFrame.setCurrentIndex(0)
                        if sender in [self.dropdown_oam_entry, self.dropdown_oam_anim, *self.FILEOPEN_WIDGETS]:
                            self.fileEdited_object.oamsec_anim = lib.oam.Animation.fromParent(self.fileEdited_object.oamsec, self.dropdown_oam_anim.currentIndex())
                            self.checkbox_oam_animLoop.setChecked(self.fileEdited_object.oamsec_anim.isLooping)
                            self.field_oam_animLoopStart.setEnabled(self.fileEdited_object.oamsec_anim.isLooping)
                            self.button_oam_animPlay.autoPause()
                            if self.fileEdited_object.oamsec_anim.isLooping:
                                self.field_oam_animLoopStart.setValue(self.fileEdited_object.oamsec_anim.loopStart)
                            else:
                                self.field_oam_animLoopStart.setValue(0)
                            self.dropdown_oam_animFrame.clear()
                            if len(self.fileEdited_object.oamsec_anim.frames) > 0:
                                for i in range(len(self.fileEdited_object.oamsec_anim.frames)-1):
                                    self.dropdown_oam_animFrame.addItem(f"frame {i}")
                                self.dropdown_oam_animFrame.previousIndex = 0
                                self.dropdown_oam_animFrame.setCurrentIndex(0)
                            else:
                                self.dropdown_oam_animFrame.previousIndex = -1
                        
                        if sender == self.button_oam_animFrameAdd:
                            self.button_file_save.setEnabled(True)
                            self.fileEdited_object.oamsec_anim.frames.insert(self.dropdown_oam_animFrame.currentIndex()+1, [0,1])
                            self.dropdown_oam_animFrame.addItem(f"frame {self.dropdown_oam_animFrame.count()}")
                            self.dropdown_oam_animFrame.setCurrentIndex(self.dropdown_oam_animFrame.currentIndex()+1)

                        if sender == self.button_oam_animFrameRemove:
                            if self.dropdown_oam_animFrame.count() == 0: return
                            self.button_file_save.setEnabled(True)
                            self.fileEdited_object.oamsec_anim.frames.pop(self.dropdown_oam_animFrame.currentIndex())
                            self.dropdown_oam_animFrame.removeItem(self.dropdown_oam_animFrame.count()-1)

                        if sender in [self.button_oam_animFrameAdd, self.button_oam_animFrameRemove, self.dropdown_oam_animFrame, self.dropdown_oam_entry, self.dropdown_oam_anim, *self.FILEOPEN_WIDGETS]:
                            if self.dropdown_oam_animFrame.count() == 0:
                                self.field_oam_animFrameId.setValue(0)
                                self.field_oam_animFrameDuration.setValue(0)
                            else:
                                if sender is not self.button_oam_animFrameRemove and (self.dropdown_oam_animFrame.previousIndex != self.dropdown_oam_animFrame.currentIndex() and self.button_file_save.isEnabled()):
                                    isDurationfix = self.dropdown_oam_animFrame.previousIndex > 0 and self.field_oam_animFrameDuration.value() >= 0xFE
                                    if isDurationfix:
                                        if self.field_oam_animFrameDuration.value() == 0xFE:
                                            self.field_oam_animFrameId.setValue(self.dropdown_oam_animFrame.previousIndex) # loop to current index neutralizes the loop
                                        elif self.field_oam_animFrameDuration.value() == 0xFF:
                                            self.field_oam_animFrameDuration.setValue(0)
                                    self.fileEdited_object.oamsec_anim.frames[self.dropdown_oam_animFrame.previousIndex] = [
                                        self.field_oam_animFrameId.value(),
                                        self.field_oam_animFrameDuration.value()]
                                self.field_oam_animFrameId.setValue(self.fileEdited_object.oamsec_anim.frames[self.dropdown_oam_animFrame.currentIndex()][0])
                                self.field_oam_animFrameDuration.setValue(self.fileEdited_object.oamsec_anim.frames[self.dropdown_oam_animFrame.currentIndex()][1])
                                self.dropdown_oam_animFrame.previousIndex = self.dropdown_oam_animFrame.currentIndex()
                        
                        frame_current = []
                        if len(self.fileEdited_object.oamsec.frameTable) > 0:
                            try:
                                if self.tabs_oam.currentWidget() == self.page_oam_frames:
                                    self.fileEdited_object.frameIndex = self.dropdown_oam_objFrame.currentIndex() if self.dropdown_oam_objFrame.currentIndex() != -1 else 0   
                                elif self.tabs_oam.currentWidget() == self.page_oam_anims:
                                    self.fileEdited_object.frameIndex = self.field_oam_animFrameId.value() if self.field_oam_animFrameId.isEnabled() else 0
                                frame_current = self.fileEdited_object.oamsec.frameTable[self.fileEdited_object.frameIndex]
                                #print(f"section id: {frame_current[2]}")
                            except IndexError:
                                print(f"invalid frame!\nanim: {self.dropdown_oam_anim.currentIndex()}\nframe:{self.dropdown_oam_objFrame.currentIndex()}")
                        if frame_current != []:
                            if sender in [self.dropdown_oam_entry, self.dropdown_oam_anim, self.dropdown_oam_animFrame, self.field_oam_animFrameId,
                                          self.button_oam_animFrameAdd, self.button_oam_animFrameRemove, 
                                          self.dropdown_oam_objFrame, self.tabs_oam, self.button_reload, *self.FILEOPEN_WIDGETS]:
                                self.file_content_oam.scene().clear()
                                OAMRect = QtCore.QRectF(-128, -128, 256, 256)
                                crosshairPen = QtGui.QPen()
                                crosshairPen.setWidthF(0.05) # extra thin line
                                self.file_content_oam.boundaries = self.file_content_oam.scene().addRect(OAMRect)
                                self.file_content_oam.scene().addLine(OAMRect.left(), 0, OAMRect.right(), 0, crosshairPen)
                                self.file_content_oam.scene().addLine(0, OAMRect.top(), 0, OAMRect.bottom(), crosshairPen)
                                if not isinstance(sender, lib.widget.BetterSpinBox) and sender not in [
                                    self.button_oam_animFrameAdd, self.button_oam_animFrameRemove, self.dropdown_oam_animFrame]:
                                    self.button_file_save.setDisabled(True)
                                self.fileEdited_object.objs.clear()
                                self.dropdown_oam_obj.clear()
                                #print("start")
                                frame_result = self.OAM_processFrame(
                                    self.fileEdited_object.oamsec,
                                    self.fileEdited_object.frameIndex,
                                    self.fileEdited_object.gfxsec
                                )
                                self.fileEdited_object.objs = frame_result["objs"]
                                if len(frame_result["items"]) > 0:
                                    self.file_content_oam.item_current = frame_result["items"][0]
                                if frame_result["is3D"]:
                                    self.field_objTileId.setMaximum(0xFFFF)
                                    self.slider_objSizeIndex.hide()
                                    self.group_oam_objShape.hide()
                                    self.slider_obj3DHeightIndex.show()
                                    self.slider_obj3DTileWidth.show()
                                else:
                                    self.field_objTileId.setMaximum(0x3FF)
                                    self.slider_obj3DHeightIndex.hide()
                                    self.slider_obj3DTileWidth.hide()
                                    self.slider_objSizeIndex.show()
                                    self.group_oam_objShape.show()
                                for obj_item in frame_result["items"]:
                                    self.file_content_oam.addItem(obj_item)

                                if sender == self.dropdown_oam_entry:
                                    self.file_content_oam.fitInView2()
                                self.dropdown_oam_obj.previousIndex = 0
                                self.dropdown_oam_obj.setCurrentIndex(0)

                            if sender == self.button_oam_objAdd:
                                if self.dropdown_oam_obj.count() > 128: return
                                self.button_file_save.setEnabled(True)
                                self.fileEdited_object.objs.insert(self.dropdown_oam_obj.currentIndex()+1, lib.oam.Object())
                                for item in self.file_content_oam.scene().items():
                                    if isinstance(item, lib.widget.OAMObjectItem) and item.obj_id > self.dropdown_oam_obj.currentIndex():
                                        item.obj_id += 1
                                        item.setZValue(-item.obj_id) # update depth
                                self.file_content_oam.addItem(self.OAM_updateItemGFX(self.dropdown_oam_obj.currentIndex()+1))
                                self.dropdown_oam_obj.addItem(f"object {self.dropdown_oam_obj.count()}")
                                self.dropdown_oam_obj.setCurrentIndex(self.dropdown_oam_obj.currentIndex()+1)
                                
                            if sender == self.button_oam_objRemove:
                                if self.dropdown_oam_obj.count() == 0: return
                                self.button_file_save.setEnabled(True)
                                self.fileEdited_object.objs.pop(self.dropdown_oam_obj.currentIndex())
                                for item in self.file_content_oam.scene().items():
                                    if isinstance(item, lib.widget.OAMObjectItem) and item.obj_id == self.dropdown_oam_obj.currentIndex():
                                        self.file_content_oam.scene().removeItem(item)
                                for item in self.file_content_oam.scene().items():
                                    if isinstance(item, lib.widget.OAMObjectItem) and item.obj_id > self.dropdown_oam_obj.currentIndex():
                                        item.obj_id -= 1
                                        item.setZValue(-item.obj_id) # update depth
                                self.dropdown_oam_obj.removeItem(self.dropdown_oam_obj.count()-1)

                            if sender in [self.button_oam_objAdd, self.button_oam_objRemove, self.dropdown_oam_obj, self.dropdown_oam_entry, self.dropdown_oam_objFrame, self.tabs_oam, self.file_content_oam.scene(), *self.FILEOPEN_WIDGETS]:
                                #print(f"{frame[0]:02X}")
                                #print(f"frame: {self.dropdown_oam_objFrame.currentIndex()}")
                                if self.tabs_oam.currentWidget()!=self.page_oam_frames:return
                                if self.dropdown_oam_obj.currentIndex() == -1: return
                                if sender is not self.button_oam_objRemove and self.dropdown_oam_obj.previousIndex != self.dropdown_oam_obj.currentIndex() and self.button_file_save.isEnabled(): # save state of previous object
                                    obj_prev = self.fileEdited_object.objs[self.dropdown_oam_obj.previousIndex]
                                    obj_prev.tileId = self.field_objTileId.value()
                                    obj_prev.flip_h = self.checkbox_objFlipH.isChecked()
                                    obj_prev.flip_v = self.checkbox_objFlipV.isChecked()
                                    if isinstance(obj_prev, lib.oam.Object3D):
                                        obj_prev.heightIndex = self.slider_obj3DHeightIndex.sl.value()
                                        obj_prev.tile_width_index = self.slider_obj3DTileWidth.sl.value()
                                    else:
                                        obj_prev.sizeIndex = self.slider_objSizeIndex.sl.value()
                                        obj_prev.shape = self.buttonGroup_oam_objShape.checkedId()
                                    obj_prev.x = self.field_objX.value()
                                    obj_prev.y = self.field_objY.value()
                                offset = self.fileEdited_object.oamsec.frameTable_offset + frame_current[0] + self.dropdown_oam_obj.currentIndex()*0x04
                                self.relative_address = self.fileEdited_object.address_list[self.dropdown_oam_entry.currentIndex()][0] + offset
                                self.field_address.setValue(self.relative_address + self.base_address)
                                obj = self.fileEdited_object.objs[self.dropdown_oam_obj.currentIndex()]#lib.oam.Object(oamsec.data[offset:offset+0x04])
                                self.dropdown_oam_obj.previousIndex = self.dropdown_oam_obj.currentIndex()
                                self.field_objTileId.setValue(obj.tileId)
                                self.checkbox_objFlipH.setChecked(obj.flip_h)
                                self.checkbox_objFlipV.setChecked(obj.flip_v)
                                if isinstance(obj, lib.oam.Object3D):
                                    self.slider_obj3DHeightIndex.sl.setValue(obj.heightIndex)
                                    self.slider_obj3DTileWidth.sl.setValue(obj.tile_width_index)
                                else:
                                    self.slider_objSizeIndex.sl.setValue(obj.sizeIndex)
                                    self.group_oam_objShape.findChildren(QtWidgets.QRadioButton)[obj.shape].setChecked(True)
                                    self.slider_objSizeIndex.setLabels(lib.oam.SPRITE_DIMENSIONS[self.buttonGroup_oam_objShape.checkedId()])
                                self.field_objX.setValue(obj.x)
                                self.field_objY.setValue(obj.y)
                            if sender in [self.button_oam_objAdd, self.button_oam_objRemove, self.dropdown_oam_obj, self.button_oam_objSelect]:
                                for item in self.file_content_oam.scene().items():
                                    if isinstance(item, lib.widget.OAMObjectItem):
                                        item.setSelected(item.obj_id == self.dropdown_oam_obj.currentIndex())
                        else:
                            print("empty frame!", self.fileEdited_object.oamsec.frameTable)
                    elif self.fileDisplayState == "PAnm":
                        if sender in self.FILEOPEN_WIDGETS:
                            self.fileEdited_object = lib.panim.File(self.rom.files[current_id])
                            self.dropdown_gfx_depth.setCurrentIndex(1)
                            self.dropdown_panm_oamEntry.clear()
                            for i in range(lib.oam.File(self.rom.getFileByName("obj_dat.bin")).entryCount):
                                self.dropdown_panm_oamEntry.addItem("oam entry "+str(i))
                            self.dropdown_panm_oamEntry.setCurrentIndex(0)
                            self.dropdown_panm_entry.clear()
                            for i in range(self.fileEdited_object.animCount):
                                self.dropdown_panm_entry.addItem("palette animation "+str(i))
                            self.dropdown_panm_entry.setCurrentIndex(0)
                            self.dropdown_panm_entry.previousIndex = 0
                        anim_current = self.fileEdited_object.anims[self.dropdown_panm_entry.currentIndex()]
                        palette_current = self.fileEdited_object.palettes[self.dropdown_panm_entry.currentIndex()]
                        if sender in [self.dropdown_panm_entry, *self.FILEOPEN_WIDGETS]:
                            self.layout_colorpick.rearrange(2, len(palette_current.colorTable)) # rearrange palette button layout for this mode
                            if self.button_file_save.isEnabled():
                                self.fileEdited_object.anims[self.dropdown_panm_entry.previousIndex].isLooping = self.checkbox_panm_loop.isChecked()
                                self.fileEdited_object.anims[self.dropdown_panm_entry.previousIndex].loopStart = self.field_panm_loopStart.value()
                                self.fileEdited_object.palettes[self.dropdown_panm_entry.previousIndex].colorSlot0 = self.field_panm_colorSlot0.value()
                                self.fileEdited_object.palettes[self.dropdown_panm_entry.previousIndex].colorSlot1 = self.field_panm_colorSlot1.value()
                            self.dropdown_panm_frame.clear()
                            for i in range(len(self.fileEdited_object.anims[self.dropdown_panm_entry.currentIndex()].frames)-1):
                                self.dropdown_panm_frame.addItem("frame "+str(i))
                            self.dropdown_panm_frame.setCurrentIndex(0)
                            self.setPalette([color for group in self.fileEdited_object.palettes[self.dropdown_panm_entry.currentIndex()].colorTable for color in group])
                            self.checkbox_panm_loop.setChecked(anim_current.isLooping)
                            self.field_panm_loopStart.setValue(anim_current.loopStart)
                            self.field_panm_colorSlot0.setValue(palette_current.colorSlot0)
                            self.field_panm_colorSlot1.setValue(palette_current.colorSlot1)
                        if sender in [self.dropdown_panm_frame, self.dropdown_panm_entry, self.dropdown_panm_oamEntry, *self.FILEOPEN_WIDGETS]:
                            frame_current = anim_current.frames[self.dropdown_panm_frame.currentIndex()]
                            if self.button_file_save.isEnabled():
                                self.fileEdited_object.anims[self.dropdown_panm_entry.previousIndex].frames[self.dropdown_panm_frame.previousIndex]\
                                = [self.field_panm_frameId.value(), self.field_panm_frameDuration.value()]
                            self.field_panm_frameId.setValue(frame_current[0])
                            self.field_panm_frameDuration.setValue(frame_current[1])
                            # load some object to preview palette effects
                            palette_preview = [None]*16
                            palette_preview[palette_current.colorSlot0] = self.gfx_palette[frame_current[0]*2]
                            palette_preview[palette_current.colorSlot1] = self.gfx_palette[frame_current[0]*2+1]
                            frame_result = self.OAM_processFrame(["obj_dat.bin", self.dropdown_panm_oamEntry.currentIndex()], 0, palette=palette_preview)["items"]
                            self.gfx_view_panm.scene().clear()
                            OAMRect = QtCore.QRectF(-128, -128, 256, 256)
                            self.gfx_view_panm.scene().addRect(OAMRect)
                            for item in frame_result:
                                self.gfx_view_panm.scene().addItem(item)
                            if sender is not self.dropdown_panm_frame:
                                self.gfx_view_panm.fitInView2(False)
                            self.dropdown_panm_frame.previousIndex = self.dropdown_panm_frame.currentIndex()
                            if sender == self.dropdown_panm_entry:
                                self.dropdown_panm_entry.previousIndex = self.dropdown_panm_entry.currentIndex()
                    elif self.fileDisplayState == "Font":
                        if sender in self.FILEOPEN_WIDGETS:
                            self.layout_colorpick.rearrange(2, 1)
                            self.dropdown_gfx_depth.setCurrentIndex(0)
                            self.fileEdited_object = lib.font.Font(self.rom.files[current_id])
                            self.relative_address = self.fileEdited_object.CHR_ADDRESS
                            self.field_font_charCount.setValue(self.fileEdited_object.char_count)
                            self.field_font_width.setValue(self.fileEdited_object.char_width)
                            self.field_font_height.setValue(self.fileEdited_object.char_height)
                            self.label_font_indexingSpace.setText("indexing space: " + lib.datconv.numToStr(self.fileEdited_object.indexing_space, self.displayBase, self.displayAlphanumeric))
                            self.label_font_size.setText("font size: " + lib.datconv.numToStr(self.fileEdited_object.font_size, self.displayBase, self.displayAlphanumeric))
                            self.label_font_unusedStr.setText("unused string: " + self.fileEdited_object.unused_string)
                            self.setPalette(self.GFX_PALETTES[1])
                            self.field_address.setMinimum(self.base_address+self.fileEdited_object.CHR_ADDRESS)
                        self.file_content_gfx.resetScene()
                        self.tile_width = math.ceil(self.field_font_width.value()/8)*8
                        self.tile_height = self.field_font_height.value()
                        self.draw_tilesQImage_fromBytes(self.file_content_gfx,
                                                   self.rom.files[current_id][self.relative_address:self.relative_address+self.fileEdited_object.font_size],
                                                   algorithm=list(lib.datconv.CompressionAlgorithmEnum)[self.dropdown_gfx_depth.currentIndex()],
                                                   grid=True)
                    elif self.fileDisplayState == "Sound":
                        self.file_content_text.setReadOnly(True)
                        self.file_content_text.setPlainText("Sound editor is not yet implemented.\n Right click on this file > open Sound Archive\nor click on the sound icon in the toolbar to open sound archive viewer.")
                        self.field_address.setDisabled(True)
                    elif self.fileDisplayState == "VX":
                        if isVXSupported:
                            self.field_address.setDisabled(True)
                            if sender in self.FILEOPEN_WIDGETS:
                                self.fileEdited_object = lib.act.ActImagine()
                                self.fileEdited_object.load_vx(self.rom.files[current_id])
                                #print(self.rom.files[current_id][5:6].hex()+self.rom.files[current_id][4:5].hex())
                                self.field_vxHeader_length.setValue(self.fileEdited_object.frames_qty)
                                self.field_vxHeader_width.setValue(self.fileEdited_object.frame_width)
                                self.field_vxHeader_height.setValue(self.fileEdited_object.frame_height)
                                self.field_vxHeader_framerate.setValue(self.fileEdited_object.frame_rate)
                                self.field_vxHeader_quantizer.setValue(self.fileEdited_object.quantizer)
                                self.field_vxHeader_sampleRate.setValue(self.fileEdited_object.audio_sample_rate)
                                self.field_vxHeader_streamCount.setValue(self.fileEdited_object.audio_streams_qty)
                                self.field_vxHeader_frameSizeMax.setValue(self.fileEdited_object.frame_data_size_max)
                                self.field_vxHeader_audioExtraDataOffset.setValue(self.fileEdited_object.audio_extradata_offset)
                                self.field_vxHeader_seekTableOffset.setValue(self.fileEdited_object.seek_table_offset)
                                self.field_vxHeader_seekTableEntryCount.setValue(self.fileEdited_object.seek_table_entries_qty)
                        else:
                            self.widget_set = WidgetSets.EMPTY
                            self.file_content_text.setReadOnly(True)
                            self.file_content_text.setPlainText("VX editor is missing required dependencies to function.\n Make sure the actimagine library is installed in the appropriate folder.")
                            self.field_address.setDisabled(True)
                    elif self.fileDisplayState == "Model":
                        self.file_content_model.setFocus()
                        self.field_address.setDisabled(True)
                        try:
                            if sender in self.FILEOPEN_WIDGETS:
                                self.fileEdited_object = lib.model.File(self.rom.files[current_id])
                                self.dropdown_model_entry.clear()
                                for i in range(self.fileEdited_object.entryCount):
                                    self.dropdown_model_entry.addItem(f"model {i}")
                            model = lib.model.ModelHeader(self.fileEdited_object.data[self.fileEdited_object.address_list[self.dropdown_model_entry.currentIndex()][0]:])
                        except Exception as e:
                            print(e)
                            QtWidgets.QMessageBox.critical(
                                self,
                                "Error loading 3D model",
                                "The editor was unable to decode the header of this file or its geometry entries.\nMake sure the file you are trying to open is a model file."
                            )
                            return
                        if sender in [self.dropdown_model_entry, *self.FILEOPEN_WIDGETS]:
                            self.dropdown_model_geometry.clear()
                            for g in model.geometries:
                                self.dropdown_model_geometry.addItem(g.name)
                        if sender in [self.dropdown_model_geometry, self.dropdown_model_entry, *self.FILEOPEN_WIDGETS]:
                            gheader = model.geometries[self.dropdown_model_geometry.currentIndex()]
                            geometry = lib.model.Geometry(model.data[gheader.geometry_offset:gheader.geometry_offset+gheader.geometry_size])
                            if self.file_content_model.isUsable:
                                self.file_content_model.loadModel(geometry.commands, geometry.params)
                    elif self.fileDisplayState == "Level":
                        self.field_address.setDisabled(True)
                        self.file_content_text.setReadOnly(True)
                        self.file_content_text.setPlainText("Editing the tileset/screenset files directly from the File Explorer tab is not supported.\nYou can switch over to the Level Editor tab to view and edit the tileset.")
                    else:
                        self.field_address.setDisabled(True)
                        self.file_content_text.setReadOnly(True)
                        if self.fileDisplayState == "None":
                            file_knowledge = "unknown"
                        else:
                            file_knowledge = "not supported at the moment"
                        self.file_content_text.setPlainText(f"This file's format is {file_knowledge}.\n Go to [View > Converted formats] to disable file interpretation and view hex data.")
                else:# if in hex display mode
                    self.widget_set = WidgetSets.HEX
                    #hex_string = self.rom.files[current_id][self.relative_address:self.relative_address+self.file_content_text.page_charcount()].hex()
                    hex_string = ""
                    for i in range(0, self.file_content_text.page_linecount()*0x10):
                        if i > 0 and i % 0x10 == 0:
                            hex_string += "\n"
                        hex_string += self.rom.files[current_id][self.relative_address+i:self.relative_address+i+1].hex()
                        hex_string += " "
                    self.file_content_text.setLineWrapMode(lib.widget.LongTextEdit.LineWrapMode.NoWrap)
                    self.file_content_text.setPlainText(hex_string)
                self.file_content_text.setDisabled(False)
            else:# if it's a folder
                self.label_file_size.setText(f"Size: N/A")
                self.field_address.setDisabled(True)
                self.file_content_text.setPlainText("")
                self.file_content_text.setDisabled(True)
            # code that applies to any item
            self.exportAction.setDisabled(False)
            self.replaceAction.setDisabled(False)
        else:# Nothing is selected, reset edit space
            self.field_address.setDisabled(True)
            self.label_file_size.setText("Size: N/A")
            self.file_content_text.clear()
            self.file_content_text.setDisabled(True)
            self.exportAction.setDisabled(True)
            self.replaceAction.setDisabled(True)

    def loadDialogueName(self):
        self.button_dialogueNames_save.setDisabled(True)
        index = self.dropdown_dialogueNames.currentIndex()
        self.textEdit_dialogueNames.blockSignals(True)
        if index == -1:
            self.textEdit_dialogueNames.clear()
            return
        arm9_data = self.arm9_decompressed.save()
        addr = self.gamedat.arm9Addrs["dialogue names " + self.dropdown_dialogueNames_lang.currentText()]
        name = arm9_data[addr+index*0x0C:addr+(index+1)*0x0C]
        self.textEdit_dialogueNames.charmap = self.gamedat.charmaps["names "+self.dropdown_dialogueNames_lang.currentText()]
        self.textEdit_dialogueNames.setPlainText(lib.dialogue.DialogueFile.binToText(name, self.textEdit_dialogueNames.charmap))
        self.textEdit_dialogueNames.blockSignals(False)

    def unloadTileProperties(self):
        for i in range(self.layout_metaTile_properties.count()):
            layout = self.layout_metaTile_properties.itemAt(i)
            if isinstance(layout, QtWidgets.QLayout):
                for j in range(layout.count()):
                    layout.itemAt(j).widget().setDisabled(True)

    def loadTileProperties(self):
        if self.tabs_level_tileset.currentWidget() is None: return
        view: lib.widget.TilesetView = self.tabs_level_tileset.currentWidget().children()[0]
        if not view.scene().isActive(): return
        if len(view.scene().selectedItems()) == 0:
            self.unloadTileProperties()
            return
        level = self.levelEdited_object.levels[self.dropdown_level_type.currentIndex()]
        for i in range(self.layout_metaTile_properties.count()):
            layout = self.layout_metaTile_properties.itemAt(i)
            if isinstance(layout, QtWidgets.QLayout):
                for j in range(layout.count()):
                    layout.itemAt(j).widget().blockSignals(True)
        for w in self.group_metaTile_gfx.children():
                w.blockSignals(True)

        if len(view.scene().selectedItems()) == 1:
            metaTile_index = view.metaTiles.index(*view.scene().selectedItems())
            self.group_metaTile_gfx.setTitle(f"Meta Tile {metaTile_index:04X} Graphics")
            attr = level.collision[metaTile_index][1]
            attr_shape = (level.collision[metaTile_index][0] & 0xF0) >> 4
            self.dropdown_metaTile_collisionShape.setCurrentIndex(level.collision[metaTile_index][0] & 0x0F)
            self.field_metaTile_topLeft_id.setValue(level.metaTiles[metaTile_index][0] & 0x03FF)
            self.checkbox_metaTile_topLeft_flipH.setChecked((level.metaTiles[metaTile_index][0] & 0x400) >> (8+2))
            self.field_metaTile_topLeft_attr.setValue((level.metaTiles[metaTile_index][0] & 0xF000) >> (8+4))
            self.checkbox_metaTile_topLeft_flipV.setChecked((level.metaTiles[metaTile_index][0] & 0x800) >> (8+3))
            self.field_metaTile_topRight_id.setValue(level.metaTiles[metaTile_index][1] & 0x03FF)
            self.checkbox_metaTile_topRight_flipH.setChecked((level.metaTiles[metaTile_index][1] & 0x400) >> (8+2))
            self.field_metaTile_topRight_attr.setValue((level.metaTiles[metaTile_index][1] & 0xF000) >> (8+4))
            self.checkbox_metaTile_topRight_flipV.setChecked((level.metaTiles[metaTile_index][1] & 0x800) >> (8+3))
            self.field_metaTile_bottomLeft_id.setValue(level.metaTiles[metaTile_index][2] & 0x03FF)
            self.checkbox_metaTile_bottomLeft_flipH.setChecked((level.metaTiles[metaTile_index][2] & 0x400) >> (8+2))
            self.field_metaTile_bottomLeft_attr.setValue((level.metaTiles[metaTile_index][2] & 0xF000) >> (8+4))
            self.checkbox_metaTile_bottomLeft_flipV.setChecked((level.metaTiles[metaTile_index][2] & 0x800) >> (8+3))
            self.field_metaTile_bottomRight_id.setValue(level.metaTiles[metaTile_index][3] & 0x03FF)
            self.checkbox_metaTile_bottomRight_flipH.setChecked((level.metaTiles[metaTile_index][3] & 0x400) >> (8+2))
            self.field_metaTile_bottomRight_attr.setValue((level.metaTiles[metaTile_index][3] & 0xF000) >> (8+4))
            self.checkbox_metaTile_bottomRight_flipV.setChecked((level.metaTiles[metaTile_index][3] & 0x800) >> (8+3))
        else:
            attr = 0x00
            attr_shape = 0x0
            self.group_metaTile_gfx.setTitle(f"Meta Tile Graphics - {len(view.scene().selectedItems())} selected")
            self.dropdown_metaTile_collisionShape.setCurrentIndex(0)
            self.field_metaTile_topLeft_id.setValue(0)
            self.field_metaTile_topRight_id.setValue(0)
            self.field_metaTile_bottomLeft_id.setValue(0)
            self.field_metaTile_bottomRight_id.setValue(0)
            self.field_metaTile_topLeft_id.setValue(0)
            self.checkbox_metaTile_topLeft_flipH.setChecked(False)
            self.field_metaTile_topLeft_attr.setValue(0)
            self.checkbox_metaTile_topLeft_flipV.setChecked(False)
            self.field_metaTile_topRight_id.setValue(0)
            self.checkbox_metaTile_topRight_flipH.setChecked(False)
            self.field_metaTile_topRight_attr.setValue(0)
            self.checkbox_metaTile_topRight_flipV.setChecked(False)
            self.field_metaTile_bottomLeft_id.setValue(0)
            self.checkbox_metaTile_bottomLeft_flipH.setChecked(False)
            self.field_metaTile_bottomLeft_attr.setValue(0)
            self.checkbox_metaTile_bottomLeft_flipV.setChecked(False)
            self.field_metaTile_bottomRight_id.setValue(0)
            self.checkbox_metaTile_bottomRight_flipH.setChecked(False)
            self.field_metaTile_bottomRight_attr.setValue(0)
            self.checkbox_metaTile_bottomRight_flipV.setChecked(False)

        self.checkbox_metaTile_attrRospark.setChecked(attr_shape & 0b0001)
        self.checkbox_metaTile_attrWaterfall.setChecked(attr_shape & 0b0010)
        self.checkbox_metaTile_attrUnk2.setChecked(attr_shape & 0b0100)
        self.checkbox_metaTile_attrMetal.setChecked(attr_shape & 0b1000)
        self.checkbox_metaTile_attrSpike.setChecked(attr & 0b00000001)
        self.checkbox_metaTile_attrWater.setChecked(attr & 0b00000010)
        self.checkbox_metaTile_attrNoCeilHang.setChecked(attr & 0b00000100)
        self.checkbox_metaTile_attrNoWalljump.setChecked(attr & 0b00001000)
        self.checkbox_metaTile_attrSand.setChecked(attr & 0b00010000)
        self.group_metaTile_attrConvey.findChildren(QtWidgets.QRadioButton)[(attr & 0b01100000) >> 5].setChecked(True)
        self.checkbox_metaTile_attrPlat.setChecked(attr & 0b10000000)

        for i in range(self.layout_metaTile_properties.count()):
            layout = self.layout_metaTile_properties.itemAt(i)
            if isinstance(layout, QtWidgets.QLayout):
                for j in range(layout.count()):
                    layout.itemAt(j).widget().blockSignals(False)
                    layout.itemAt(j).widget().setEnabled(True)
        for w in self.group_metaTile_gfx.children():
                w.blockSignals(False)

    def changeTileProperty(self, attrList:list, listIndex:int, bitstring: str, val: int):
        view: lib.widget.TilesetView = self.tabs_level_tileset.currentWidget().children()[0]
        self.button_level_save.setEnabled(bool(view.scene().selectedItems()) or self.button_level_save.isEnabled())
        for item in view.scene().selectedItems():
            metaTile_index = view.metaTiles.index(item)
            bitmask = int(bitstring, 2)
            shiftL = len(bitstring)-1 - bitstring.rindex('0')
            attrList[metaTile_index][listIndex] = \
                (attrList[metaTile_index][listIndex] & bitmask) | (val << shiftL)

    def changeTileShape(self):
        level = self.levelEdited_object.levels[self.dropdown_level_type.currentIndex()]
        self.changeTileProperty(level.collision, 0, "11110000", self.dropdown_metaTile_collisionShape.currentIndex())

    def changeTileShapeAttr(self, index:int, val:bool):
        level = self.levelEdited_object.levels[self.dropdown_level_type.currentIndex()]
        self.changeTileProperty(level.collision, 0, "00001111", val << index)

    def changeTileAttr(self, bitmask: str, val: bool):
        level = self.levelEdited_object.levels[self.dropdown_level_type.currentIndex()]
        self.changeTileProperty(level.collision, 1, bitmask, val)
        
    def changeTileGfx(self, index:int, bitmask: int, val: bool):
        level = self.levelEdited_object.levels[self.dropdown_level_type.currentIndex()]
        bitstring = bin(bitmask).removeprefix("0b").zfill(16)
        print(bitmask, bitstring)
        self.changeTileProperty(level.metaTiles, index, bitstring, val)

    def loadEntityProperties(self):
        if not self.gfx_view_level.scene().isActive() or len(self.gfx_view_level.scene().selectedItems()) == 0:
            for w in self.page_level_entities_coords.findChildren(lib.widget.LabeledSpinBox):
                w.setEnabled(False)
            for w in self.page_level_entities_slots.findChildren(lib.widget.LabeledSpinBox):
                w.setEnabled(False)
            return
        for w in self.page_level_entities_coords.findChildren(lib.widget.LabeledSpinBox):
            w.setEnabled(True)
        for w in self.page_level_entities_slots.findChildren(lib.widget.LabeledSpinBox):
            w.setEnabled(True)
        item: lib.widget.LevelEntityItem = self.gfx_view_level.scene().selectedItems()[0]
        #print(item)
        for w in self.page_level_entities_coords.findChildren(lib.widget.LabeledSpinBox):
            w.blockSignals(True)
        for w in self.page_level_entities_slots.findChildren(lib.widget.LabeledSpinBox):
            w.blockSignals(True)

        self.tabs_level.setCurrentWidget(self.page_level_entities)
        entities = self.levelEdited_ovl_object.entities

        self.label_level_entities_coords_id.setText(f"Entity Index: {lib.datconv.numToStr(item.coordIndex, self.displayBase, self.displayAlphanumeric)}")
        self.field_level_entities_coords_x.setValue(entities.coords.entityList[item.coordIndex]["x"])
        self.field_level_entities_coords_y.setValue(entities.coords.entityList[item.coordIndex]["y"])
        self.field_level_entities_coords_slot.setValue(entities.coords.entityList[item.coordIndex]["slot"])

        slot = entities.coords.entityList[item.coordIndex]["slot"]
        self.label_level_entities_slots_id.setText(f"Slot Index: {lib.datconv.numToStr(slot, self.displayBase, self.displayAlphanumeric)}")
        self.field_level_entities_slots_attr.setValue(entities.slots.entityList[slot]["flag"])
        self.field_level_entities_slots_kind.setValue(entities.slots.entityList[slot]["kind"])
        self.field_level_entities_slots_subkind.setValue(entities.slots.entityList[slot]["subkind"])
        self.field_level_entities_slots_role.setValue(entities.slots.entityList[slot]["role"])
        self.field_level_entities_slots_modifier.setValue(entities.slots.entityList[slot]["modifier"])
        self.field_level_entities_slots_unk5.setValue(entities.slots.entityList[slot]["unk5"])
        self.field_level_entities_slots_unk6.setValue(entities.slots.entityList[slot]["unk6"])
        self.field_level_entities_slots_unk7.setValue(entities.slots.entityList[slot]["unk7"])
        self.field_level_entities_slots_unk8.setValue(entities.slots.entityList[slot]["unk8"])
        self.field_level_entities_slots_unk9.setValue(entities.slots.entityList[slot]["unk9"])
        self.field_level_entities_slots_unkA.setValue(entities.slots.entityList[slot]["unkA"])
        self.field_level_entities_slots_unkB.setValue(entities.slots.entityList[slot]["unkB"])

        for w in self.page_level_entities_coords.findChildren(lib.widget.BetterSpinBox):
            w.blockSignals(False)
        for w in self.page_level_entities_slots.findChildren(lib.widget.BetterSpinBox):
            w.blockSignals(False)

    def changeEntityAttribute(self, dict_list, dict_index:int, dict_key:str, value):
        if dict_index is None: return
        dict_list[dict_index][dict_key] = value
        if len(self.gfx_view_level.scene().selectedItems()) and isinstance(self.gfx_view_level.scene().selectedItems()[0], lib.widget.LevelEntityItem):
            self.levelEdited_ovl_object.entities.slots.updateName(self.field_level_entities_coords_slot.value(), fromDict=True)
            self.gfx_view_level.scene().selectedItems()[0].updateInfo(
                self.levelEdited_ovl_object.entities.coords.entityList[self.gfx_view_level.scene().selectedItems()[0].coordIndex],
                self.levelEdited_ovl_object.entities.slots.nameList[self.field_level_entities_coords_slot.value()]
            ) 

    def loadOvelrayStructAddressTable(self): # called on ROM load
        addr_levelt = self.gamedat.arm9Addrs["level"]
        arm9_bin = self.arm9_decompressed.save()
        entityt_size = arm9_bin[self.gamedat.arm9Addrs["entity"]+0x04:].find(bytes(4))+0x04
        #print(f"calculated overlay table size: 0x{entityt_size:02X}", "vs expected (ZX/ZXA) 0x120/0x10C")
        #addr_entityunkt = self.gamedat.arm9Addrs["entity"]+0*entityt_size # main routine pointer? 4 bytes of data, usually at 0x01 after start of overlay?
        addr_entityPrelt = self.gamedat.arm9Addrs["entity"]+1*entityt_size # Preload Entity?
        addr_entityCoordt = self.gamedat.arm9Addrs["entity"]+2*entityt_size # coordinates
        addr_entitySlott = self.gamedat.arm9Addrs["entity"]+3*entityt_size # slot defs
        self.levelEdited_ovlTable["entity prel"].clear()
        self.levelEdited_ovlTable["entity slot"].clear()
        self.levelEdited_ovlTable["entity coord"].clear()
        self.levelEdited_ovlTable["level"].clear()
        skip_level = 0
        skip_entity = 0
        if addr_levelt == 0:
            print("No ARM9 overlay pointer table address provided for entities of current game!")
        def get_addr(table_addr: int, index: int, skip: int=0):
            return int.from_bytes(arm9_bin[table_addr+(index-skip)*0x04:table_addr+0x04+(index-skip)*0x04], byteorder='little')
        #print(entityt_size//0x4, self.dropdown_level_area.count())
        for i in range(self.dropdown_level_area.count()):
            addr_level = get_addr(addr_levelt, i, skip_level)
            addr_entityPrel = get_addr(addr_entityPrelt, i, skip_entity)
            addr_entityCoord = get_addr(addr_entityCoordt, i, skip_entity)
            addr_entitySlot = get_addr(addr_entitySlott, i, skip_entity)
            if self.tree_arm9Ovltable.topLevelItem(int(self.dropdown_level_area.itemText(i))) is None: break
            if lib.datconv.strToNum(self.tree_arm9Ovltable.topLevelItem(int(self.dropdown_level_area.itemText(i))).text(4), self.displayBase) <= 0x60 and addr_level != 0x00000000:
                print("re-ordering overlays struct table to fix level data alignment issue at", i)
                skip_level += 1
                self.levelEdited_ovlTable["level"].append(0)
            else:
                self.levelEdited_ovlTable["level"].append(addr_level)
            if lib.datconv.strToNum(self.tree_arm9Ovltable.topLevelItem(int(self.dropdown_level_area.itemText(i))).text(4), self.displayBase) <= 0x20 and addr_entityCoord != 0x00000000:
                print("re-ordering overlays struct table to fix entity data alignment issue at", i)
                skip_entity += 1
                self.levelEdited_ovlTable["entity prel"].append(0)
                self.levelEdited_ovlTable["entity coord"].append(0)
                self.levelEdited_ovlTable["entity slot"].append(0)
            else:
                self.levelEdited_ovlTable["entity prel"].append(addr_entityPrel)
                self.levelEdited_ovlTable["entity coord"].append(addr_entityCoord)
                self.levelEdited_ovlTable["entity slot"].append(addr_entitySlot)
        #print(arm9_bin[addr_entityt:addr_entityt+0x04*68].hex())
        #print([f"{addr:08X}" for addr in self.levelEdited_ovlTable["entity"]])

    def openLevel(self):
        """
        Loads the base information necessary to load a level.  
        returns 0 if successful, returns 1 if there is a problem.
        """
        self.button_level_save.setDisabled(True)
        self.button_level_export.setEnabled(False)
        self.field_level_subarea_id.setDisabled(True)
        self.lineedit_level_tilesetName.setDisabled(True)
        if self.dropdown_level_area.currentText() == "":
            return 1 # error code
        self.gfx_view_level.scene().clear()
        self.unloadTilesets()
        self.unloadScreenLayouts()
        ovlID = int(self.dropdown_level_area.currentText())
        try:
            self.levelEdited_ovl_object = lib.level.Overlay(self.rom.loadArm9Overlays([ovlID])[ovlID].data,
                                                            lib.datconv.strToNum(self.tree_arm9Ovltable.topLevelItem(ovlID).text(1), self.displayBase),
                                                            self.levelEdited_ovlTable,
                                                            self.dropdown_level_area.currentIndex(),
                                                            self.gamedat.entityNames,
                                                            self.gamedat.ramAddrs)
        except AssertionError as e:
            print("This overlay has invalid data", e)
            self.levelEdited_ovl_object = None
            return 1
        if self.levelEdited_ovl_object.struct_RAMAddress == 0:
            self.checkbox_entities_enable.setEnabled(False)
            self.checkbox_entities_gfxEnable.setEnabled(False)
            self.levelEdited_ovl_object = None
            print("Empty overlay")
            return 1
        self.checkbox_entities_enable.setEnabled(hasattr(self.levelEdited_ovl_object.entities, "coords"))
        self.checkbox_entities_gfxEnable.setEnabled(hasattr(self.levelEdited_ovl_object.entities, "coords"))
        try:
            fileID = self.rom.filenames.idOf(self.levelEdited_ovl_object.tilesetName)
        except IndexError:
            print("This overlay has no proper tileset to load")
            return 1
        try :
            self.levelEdited_object = lib.level.File(self.rom.files[fileID])
        except TypeError:
            QtWidgets.QMessageBox.critical(
                self,
                "Load Failed",
                "The tileset or its pointers may be corrupted"
            )
            return 1
        return 0

    def updateLevelareaUI(self):
        if self.button_level_save.isEnabled() and QtWidgets.QMessageBox.warning(
                self,
                "Unsaved changes",
                "You are attempting to leave the level with unsaved changes!\nDiscard changes and switch to new level?",
                QtWidgets.QMessageBox.StandardButton.Discard | QtWidgets.QMessageBox.StandardButton.Cancel
            ) == QtWidgets.QMessageBox.StandardButton.Cancel:
            self.dropdown_level_area.blockSignals(True)
            self.dropdown_level_area.setCurrentIndex(self.levelEdited_ovlTable["level"].index(self.levelEdited_ovl_object.struct_RAMAddress)) # go back to level index
            self.dropdown_level_area.blockSignals(False)
            return
        self.openLevel()
        self.buttonGroup_radar_tilesetType.blockSignals(True)
        self.radio_radar_PX.setChecked(True)
        self.buttonGroup_radar_tilesetType.blockSignals(False)
        self.dropdown_level_type.clear()
        self.dropdown_level_type.addItem("Normal Level")
        if self.levelEdited_object is not None and len(self.levelEdited_object.levels) > 1:
            self.dropdown_level_type.addItem("Radar Level")
        self.dropdown_level_type.setCurrentIndex(0)
        self.dropdown_level_type.setEnabled(self.dropdown_level_area.currentIndex() != -1)
        self.lineedit_level_tilesetName.blockSignals(True)
        self.field_level_subarea_id.blockSignals(True)
        if self.levelEdited_ovl_object is not None:
            self.field_level_subarea_id.setValue(self.levelEdited_ovl_object.subarea_id)
            self.lineedit_level_tilesetName.setText(self.levelEdited_ovl_object.tilesetName)
            self.checkbox_level_layout0.setEnabled(self.levelEdited_ovl_object.screenLayout0.size > self.levelEdited_ovl_object.screenLayout0.size_header)
            self.checkbox_level_layout1.setEnabled(self.levelEdited_ovl_object.screenLayout1.size > self.levelEdited_ovl_object.screenLayout1.size_header)
            self.checkbox_level_layout2.setEnabled(self.levelEdited_ovl_object.screenLayout2.size > self.levelEdited_ovl_object.screenLayout2.size_header)
            self.checkbox_level_layout3.setEnabled(self.levelEdited_ovl_object.screenLayout3.size > self.levelEdited_ovl_object.screenLayout3.size_header)
        else:
            self.field_level_subarea_id.setValue(0)
            self.lineedit_level_tilesetName.setText("N/A")
        self.field_level_subarea_id.blockSignals(False)
        self.lineedit_level_tilesetName.blockSignals(False)


    def unloadTilesets(self):
        self.unloadTileProperties()
        for i in range(self.tabs_level_tileset.count()):
            tab = self.tabs_level_tileset.widget(i)
            view: lib.widget.TilesetView = tab.children()[0]
            view.deleteLater()
            delattr(self, f"gfx_view_tileset_{self.tabs_level_tileset.tabText(i)}")
            tab.deleteLater()
        self.tabs_level_tileset.clear() # signals must not be blocked for this to work

    def loadTileset(self, view: lib.widget.TilesetView, gfx_table: lib.graphic.GraphicsTable, pal_list: list[int], gfx_indexes: list[int]=[]):
        print(f"load tileset {[f"{i:01X}" for i in gfx_indexes]}")
        view.metaTiles = []
        gfx_data = bytearray()
        gfx_ptrs = []
        depth_obj = lib.datconv.CompressionAlgorithmEnum.EIGHTBPP
        palette_ref = self.GFX_PALETTES[3]
        if len(set(gfx_table.getData(0)[:64])) > 1 and len(set(gfx_table.getData(0)[:32])) <= 1: #hotfixy way of checking for depth
            print("First tile is not uniform in 8bpp. Switching to 4bpp.")
            depth_obj = lib.datconv.CompressionAlgorithmEnum.FOURBPP
            palette_ref = self.GFX_PALETTES[2]
        gfx_table.padding = 8*depth_obj.depth*0x200
        if len(gfx_indexes) > 0:
            gfx_data, gfx_ptrs = gfx_table.joinData_fromindexes(gfx_indexes)
        else:
            gfx_indexes = [0, gfx_table.offsetCount-self.buttonGroup_radar_tilesetType.checkedId()]
            gfx_ptrs = [0, gfx_table.padding]
            if self.rom.filenames.idOf("elf.bin") != None:
                # compressed part has redundant tiles at the end
                gfx_data = ndspy.lz10.decompress(gfx_table.getData(gfx_indexes[0]))[:-0x200]+gfx_table.getData(gfx_indexes[1])
            else:
                gfx_data = gfx_table.getData(gfx_indexes[0])[:-0x480]+gfx_table.getData(gfx_indexes[1])[0x240:]
        if len(gfx_data) == 0:
            print("cannot load tileset without gfx")
            return
        view.scene().clearSelection() # prevent crash if multiple items selected
        view.scene().clear()
        #view.setUpdatesEnabled(False)
        pixmap = QtGui.QPixmap(16, 16)
        pixmap.fill(QtCore.Qt.GlobalColor.transparent) # ensure there is an alpha layer
        painter = QtGui.QPainter()
        painter.begin(pixmap)
        painter.setRenderHints(QtGui.QPainter.RenderHint.Antialiasing | QtGui.QPainter.RenderHint.SmoothPixmapTransform, False)
        painter.setCompositionMode(QtGui.QPainter.CompositionMode.CompositionMode_Source) # make sure the painter overwrites the pixels
        ref = QtWidgets.QGraphicsPixmapItem(QtGui.QPixmap.fromImage(lib.datconv.binToQt(gfx_data, palette_ref, depth_obj, 32, len(gfx_data)//64//32)))
        ref.setPos(-32*8-view.item_spacing*2, 0)
        view.scene().addItem(ref) # to see the gfx used to construct tileset
        gfx_data = gfx_data[:8*depth_obj.depth*0x400] # limit to range of tileId
        print("metatile loop start")
        for metaTile_index, metaTile in enumerate(self.levelEdited_object.levels[self.dropdown_level_type.currentIndex()].metaTiles):
            for tile_index, tile in enumerate(metaTile):
                flipH = (tile & 0x0400) >> (8+2)
                flipV = (tile & 0x0800) >> (8+3)
                tileId = (tile & 0x03FF)
                tile_pal = (tile & 0xF000) >> (8+4)
                gfx_offset = 8*depth_obj.depth*tileId
                gfx_index = gfx_indexes[bisect.bisect_right(gfx_ptrs, gfx_offset)-1]
                try:
                    pal = pal_list[gfx_index][tile_pal]
                except:
                    #print("palette error at gfx", gfx_index, "pal", tile_pal)
                    pal = pal_list[gfx_index][None]
                gfx_bin = gfx_data[gfx_offset:8*depth_obj.depth*(tileId+1)]
                if depth_obj == lib.datconv.CompressionAlgorithmEnum.EIGHTBPP: # Optimized method
                    img = QtGui.QImage(gfx_bin, 8, 8, depth_obj.depth, QtGui.QImage.Format.Format_Indexed8).mirrored(flipH, flipV)
                    img.raw_data = gfx_bin # keep reference to prevent crash
                    img.setColorTable(pal)
                else: # If QImage does not support loading the binary data from constructor
                    img = lib.datconv.binToQt(gfx_bin, pal, depth_obj, 1, 1).mirrored(flipH, flipV)
                painter.drawImage(8*(tile_index%2), 8*(tile_index//2), img)
            
            metaTileItem = lib.widget.TilesetItem(pixmap)
            metaTileItem.setPos((16+view.item_spacing)*(metaTile_index%view.item_columns), (16+view.item_spacing)*(metaTile_index//view.item_columns))
            view.scene().addItem(metaTileItem)
            view.metaTiles.append(metaTileItem)
        painter.end()
        view.fitInView(view.frameRect().toRectF(), QtCore.Qt.AspectRatioMode.KeepAspectRatio)
        print("load tileset end")

    def loadTilesets(self, gfx_table: lib.graphic.GraphicsTable, pal_sec: lib.level.PaletteSection, offsets: list[int]=[]):
        self.unloadTilesets()
        checkbox_list = [
            self.checkbox_level_layout0,
            self.checkbox_level_layout1,
            self.checkbox_level_layout2,
            self.checkbox_level_layout3
        ]
        count = 0
        for check in checkbox_list:
            count += (check.isChecked() and check.isEnabled())
        render_mode = bool(count > 1)
        print(f"set of tilsetOffset values: {[f"{o:04X}" for o in offsets if o is not None]}")
        pal_list: list[dict] = []
        pl: dict = {}
        for i in range(pal_sec.palHeaderCount):
            pl.clear()
            for palinfo in pal_sec.paletteHeaders[i].palettes:
                #print(palinfo[0])
                pl[palinfo[0]] = (
                    lib.datconv.BGR15_to_ARGB32(
                        pal_sec.data[pal_sec.paletteOffsets[i]+palinfo[1]:pal_sec.paletteOffsets[i]+palinfo[1]+0x200]
                    )
                )
                if render_mode:
                    pl[palinfo[0]][0] = 0x00000000 # color 0 as transparency
            pl[None] = self.GFX_PALETTES[3].copy()
            if render_mode:
                pl[None][0] = 0x00000000 # color 0 as transparency
            pal_list.append(pl.copy())
        def load_tilesetPart(offset_name: str, indexes: list[int]):
            if getattr(self, f"gfx_view_tileset_{offset_name}", None) is None:
                page = QtWidgets.QWidget()
                self.tabs_level_tileset.addTab(page, f"{offset_name}")
                setattr(self, f"gfx_view_tileset_{offset_name}", lib.widget.TilesetView(page))
                view: lib.widget.TilesetView = getattr(self, f"gfx_view_tileset_{offset_name}")
                view.scene().selectionChanged.connect(self.loadTileProperties)
                page.setLayout(QtWidgets.QGridLayout())
                page.layout().setContentsMargins(0,0,0,0)
                page.layout().addWidget(view)
                page.setObjectName(offset_name)
                self.loadTileset(view, gfx_table, pal_list, indexes)
        level = self.levelEdited_object.levels[self.dropdown_level_type.currentIndex()]
        for offset in offsets:
            # Make a list of indexes into the GraphicsTable
            if offset is not None:
                indexes = [
                    (offset & 0xF000) >> (0xC),
                    (offset & 0x0F00) >> (0x8),
                    (offset & 0x00F0) >> (0x4),
                    (offset & 0x000F) >> (0x0)
                ]
            if level == self.levelEdited_object.level:
                for check_i, check in enumerate(checkbox_list):
                    if check.isEnabled() and check.isChecked():
                        if self.levelEdited_ovl_object.layout_offset_list[check_i] == 0x00:
                            load_tilesetPart(f"{indexes[0]:00X}{indexes[1]:00X}XX", indexes[:2])
                        elif self.levelEdited_ovl_object.layout_offset_list[check_i] == 0x10:
                            load_tilesetPart(f"XX{indexes[2]:00X}X", indexes[2:3])
                        elif self.levelEdited_ovl_object.layout_offset_list[check_i] == 0x20:
                            load_tilesetPart(f"XXX{indexes[3]:00X}", indexes[3:])
                        else:
                            print(f"Unknown tilset offset 0x{self.levelEdited_ovl_object.layout_offset_list[check_i]:02X}")
                            load_tilesetPart(f"{indexes[0]:00X}{indexes[1]:00X}{indexes[2]:00X}{indexes[3]:00X}", indexes[:])
            elif level == self.levelEdited_object.level_radar:
                load_tilesetPart(f"radar{self.buttonGroup_radar_tilesetType.checkedButton().text().replace(" ", "")}", [])

    def initScreens(self):
        self.gfx_view_level.tileGroups = []
        level = self.levelEdited_object.levels[self.dropdown_level_type.currentIndex()]
        for screen_index in range(len(level.screens)):
            self.gfx_view_level.tileGroups.append([])
            for metaTile_index in range(len(level.screens[screen_index])):
                self.gfx_view_level.tileGroups[screen_index].append([])

    def loadScreen(self, layout: lib.level.ScreenLayout, screen_pos: tuple[int], x: float=0, y: float=0, z: float=0, opacity: float=1, offset_name: str=None):
        #print(f"screen {screen_id}")
        view: lib.widget.TilesetView = getattr(self, f"gfx_view_tileset_{offset_name}")
        screen_id = layout.layout[screen_pos[0]][screen_pos[1]]
        if view.metaTiles == []:
            print(f"Screen {screen_id} could not load: The tileset {offset_name} has no tiles!")
            return
        screen = self.levelEdited_object.levels[self.dropdown_level_type.currentIndex()].screens[screen_id]
        for metaTile_index, metaTile in enumerate(screen):
            item = lib.widget.LevelTileItem(index=metaTile_index, id=metaTile, screen_pos=screen_pos, layout=layout, offset_name=offset_name)
            if metaTile > len(view.metaTiles):
                print("crash", metaTile, view.metaTiles, offset_name)
            item.setPixmap(view.metaTiles[metaTile].pixmap())
            item.setPos(x + 16*(metaTile_index%16),y + 16*(metaTile_index//16))
            item.setZValue(z)
            item.setOpacity(opacity)
            self.gfx_view_level.addItem(item)
            self.gfx_view_level.tileGroups[screen_id][metaTile_index].append(item)
            item.tileGroup = self.gfx_view_level.tileGroups[screen_id][metaTile_index]
            #print(item.pos())

    def loadScreens(self, file: lib.level.File, level: lib.level.Level):
        def loadScreen_loop(layout: lib.level.ScreenLayout, slice_start: int=0, slice_end: int=4, z:int=0, opacity: float=1, radarOverride: bool=False):
            offset = None
            for i in range(layout.height):
                for j in range(layout.realWidth):
                    if j >= layout.width:
                        break # skip unused screens
                    if not radarOverride:
                        try:
                            if self.levelEdited_ovl_object.map_tilesetOffset.layout[i][j] != 0xFFFF:
                                offset = self.levelEdited_ovl_object.map_tilesetOffset.layout[i][j]
                        except IndexError as e:
                            print("offset index error", e)
                            print(i, j, "vs", len(self.levelEdited_ovl_object.map_tilesetOffset.layout), len(self.levelEdited_ovl_object.map_tilesetOffset.layout[0]))
                            try:
                                offset = self.levelEdited_ovl_object.map_tilesetOffset.layout[min(i, len(self.levelEdited_ovl_object.map_tilesetOffset.layout)-1)][min(j, len(self.levelEdited_ovl_object.map_tilesetOffset.layout[0])-1)]
                            except IndexError as e:
                                offset = self.levelEdited_ovl_object.map_tilesetOffset.layout[0][0]
                        offset_name = "X"*slice_start + f"{offset:04X}"[slice_start:slice_end] + "X"*(4-slice_end)
                    else:
                        offset = None
                        offset_name = f"radar{self.buttonGroup_radar_tilesetType.checkedButton().text().replace(" ", "")}"
                    self.loadScreen(layout, (i,j), j*(16*(8*2)+self.gfx_view_level.screenSpacing), i*(12*(8*2)+self.gfx_view_level.screenSpacing), z=z, opacity=opacity, offset_name=offset_name)
        self.initScreens()
        def get_slice(val: int):
            if val == 0x00:
                return (0, 2)
            elif val == 0x10:
                return (2, 3)
            elif val == 0x20:
                return (3, 4)
            else:
                return (0, 4)
        if level == file.level:
            if self.checkbox_level_layout3.isEnabled() and self.checkbox_level_layout3.isChecked():
                loadScreen_loop(
                    self.levelEdited_ovl_object.screenLayout3,
                    *get_slice(self.levelEdited_ovl_object.layout_offset_list[3]),
                    -self.levelEdited_ovl_object.layout_depth_list[3]*10-(self.levelEdited_ovl_object.getBGLayer(3)),
                    self.levelEdited_ovl_object.getLayoutAlpha(3)
                )
            if self.checkbox_level_layout2.isEnabled() and self.checkbox_level_layout2.isChecked():
                loadScreen_loop(
                    self.levelEdited_ovl_object.screenLayout2,
                    *get_slice(self.levelEdited_ovl_object.layout_offset_list[2]),
                    -self.levelEdited_ovl_object.layout_depth_list[2]*10-(self.levelEdited_ovl_object.getBGLayer(2)),
                    self.levelEdited_ovl_object.getLayoutAlpha(2)
                )
            if self.checkbox_level_layout1.isEnabled() and self.checkbox_level_layout1.isChecked():
                loadScreen_loop(
                    self.levelEdited_ovl_object.screenLayout1,
                    *get_slice(self.levelEdited_ovl_object.layout_offset_list[1]),
                    -self.levelEdited_ovl_object.layout_depth_list[1]*10-(self.levelEdited_ovl_object.getBGLayer(1)),
                    self.levelEdited_ovl_object.getLayoutAlpha(1)
                )
            if self.checkbox_level_layout0.isEnabled() and self.checkbox_level_layout0.isChecked():
                loadScreen_loop(
                    self.levelEdited_ovl_object.screenLayout0,
                    *get_slice(self.levelEdited_ovl_object.layout_offset_list[0]),
                    -self.levelEdited_ovl_object.layout_depth_list[0]*10-(self.levelEdited_ovl_object.getBGLayer(0)),
                    self.levelEdited_ovl_object.getLayoutAlpha(0)
                )
        elif level == file.level_radar:
            loadScreen_loop(self.levelEdited_ovl_object.screenLayout_radar, radarOverride=True)
        self.setScreenLayoutInteractible(self.buttonGroup_view_focus.checkedId())

    def unloadScreenLayout(self, parent: QtWidgets.QWidget):
        scrollArea = parent.parent().parent()
        widget_hide = self.group_view_hide.findChild(QtWidgets.QCheckBox, f"Layout {scrollArea.objectName()}")
        if widget_hide is not None:
            widget_hide.deleteLater()
        for widget in parent.findChildren(lib.widget.BetterSpinBox):
            widget.deleteLater() # delete previously generated widgets

    def unloadScreenLayouts(self):
        self.unloadScreenLayout(self.page_level_screens_layout0.widget())
        self.unloadScreenLayout(self.page_level_screens_layout1.widget())
        self.unloadScreenLayout(self.page_level_screens_layout2.widget())
        self.unloadScreenLayout(self.page_level_screens_layout3.widget())
        self.unloadScreenLayout(self.page_level_screens_layout_camera.widget())
        self.unloadScreenLayout(self.page_level_screens_layout_radar.widget())
        self.unloadScreenLayout(self.page_level_screens_map_offset.widget())
        self.unloadScreenLayout(self.page_level_screens_map_behavior.widget())

    def loadScreenLayout(self, screenLayout: lib.level.ScreenLayout | lib.level.ScreenMap, parent: QtWidgets.QWidget):
        self.unloadScreenLayout(parent)
        if screenLayout.id is not None:
            checkbox_list = [
                self.checkbox_level_layout0,
                self.checkbox_level_layout1,
                self.checkbox_level_layout2,
                self.checkbox_level_layout3
            ]
            if checkbox_list[screenLayout.id].isChecked():
                widget_layout_hide = QtWidgets.QCheckBox(f"Layout {screenLayout.id}", self.page_level_view)
                widget_layout_hide.setObjectName(f"Layout {screenLayout.id}")
                widget_layout_hide.setChecked(True)
                widget_layout_hide.toggled.connect(lambda: self.showScreenLayout(screenLayout.id, widget_layout_hide.isChecked()))
                self.group_view_hide.layout().addWidget(widget_layout_hide)
            row_len = len(screenLayout.layout[0])
            widget_parallax_x = lib.widget.BetterSpinBox(parent)
            widget_parallax_x.setMinimumWidth(50)
            widget_parallax_x.setRange(-0x800000, 0x7FFFFF + 0xFF/0x100)
            widget_parallax_x.setValue(self.levelEdited_ovl_object.layout_parallax_list[screenLayout.id][0] / 256)
            widget_parallax_x.setToolTip("Parallax X")
            widget_parallax_x.valueChanged.connect(lambda value: self.levelEdited_ovl_object.layout_parallax_list[screenLayout.id].__setitem__(0, int(value*256)))
            widget_parallax_x.valueChanged.connect(lambda: self.button_level_save.setEnabled(True))
            widget_parallax_y = lib.widget.BetterSpinBox(parent)
            widget_parallax_y.setMinimumWidth(50)
            widget_parallax_y.setRange(-0x800000, 0x7FFFFF + 0xFF/0x100)
            widget_parallax_y.setValue(self.levelEdited_ovl_object.layout_parallax_list[screenLayout.id][1] / 256)
            widget_parallax_y.setToolTip("Parallax Y")
            widget_parallax_y.valueChanged.connect(lambda value: self.levelEdited_ovl_object.layout_parallax_list[screenLayout.id].__setitem__(1, int(value*256)))
            widget_parallax_y.valueChanged.connect(lambda: self.button_level_save.setEnabled(True))
            parent.layout().addWidget(widget_parallax_x, 0, 0, 1, row_len//2)
            parent.layout().addWidget(widget_parallax_y, 0, row_len//2, 1, row_len//2)
        for row_i, row in enumerate(screenLayout.layout):
            for col_i, col in enumerate(row):
                widget = lib.widget.BetterSpinBox(parent)
                widget.isInt = True
                widget.setObjectName(f"({row_i}, {col_i})")
                widget.setToolTip(f"row {row_i}\ncolumn {col_i}")
                if isinstance(screenLayout, lib.level.ScreenMap):
                    widget.setMinimumWidth(50)
                    widget.set_numfill(4)
                    widget.setRange(0x0000, 0xFFFF)
                else:
                    widget.setMinimumWidth(35)
                    widget.set_numfill(2)
                    widget.setRange(0x00, 0xFF)
                widget.setValue(col)
                widget.valueChanged.connect(lambda: self.replaceScreen())
                widget.valueChanged.connect(lambda value, r=row_i, c=col_i: screenLayout.layout[r].__setitem__(c, int(value)))
                #widget.valueChanged.connect(lambda value, r=row_i, c=col_i: print(screenLayout.layout, screenLayout.layout[r], value, sep="\n"))
                widget.valueChanged.connect(lambda: self.button_level_save.setEnabled(True))
                parent.layout().addWidget(widget, row_i+1, col_i)

    def loadScreenLayouts(self):
        self.loadScreenLayout(self.levelEdited_ovl_object.screenLayout0, self.page_level_screens_layout0.widget())
        self.loadScreenLayout(self.levelEdited_ovl_object.screenLayout1, self.page_level_screens_layout1.widget())
        self.loadScreenLayout(self.levelEdited_ovl_object.screenLayout2, self.page_level_screens_layout2.widget())
        self.loadScreenLayout(self.levelEdited_ovl_object.screenLayout3, self.page_level_screens_layout3.widget())
        self.loadScreenLayout(self.levelEdited_ovl_object.screenLayout_camera, self.page_level_screens_layout_camera.widget())
        self.loadScreenLayout(self.levelEdited_ovl_object.screenLayout_radar, self.page_level_screens_layout_radar.widget())
        self.loadScreenLayout(self.levelEdited_ovl_object.map_tilesetOffset, self.page_level_screens_map_offset.widget())
        self.loadScreenLayout(self.levelEdited_ovl_object.map_behavior, self.page_level_screens_map_behavior.widget())

    def replaceScreen(self):
        spinbox: lib.widget.BetterSpinBox = self.sender()
        scroll_area: QtWidgets.QScrollArea = spinbox.parent().parent().parent()
        layout_id = int(scroll_area.objectName())
        screen_pos = ast.literal_eval(spinbox.objectName())
        screen_id_new: int = spinbox.value()
        screen_new = self.levelEdited_object.level.screens[screen_id_new]
        view: lib.widget.TilesetView = self.tabs_level_tileset.currentWidget().children()[0]
        for item in self.gfx_view_level.scene().items():
            if isinstance(item, lib.widget.LevelTileItem):
                if item.layout.id == layout_id and item.screen_pos == screen_pos:
                    self.gfx_view_level.tileGroups[item.screen_id][item.index].remove(item)
                    self.gfx_view_level.tileGroups[screen_id_new][item.index].append(item)
                    item.tileReplace(view.metaTiles[screen_new[item.index]])
                    item.updateToolTip()
                    item.tileGroup = self.gfx_view_level.tileGroups[screen_id_new][item.index]

    
    def showScreenLayout(self, layout_id, visible: bool=True):
        for item in self.gfx_view_level.scene().items():
            if isinstance(item, lib.widget.LevelTileItem) and item.layout.id == layout_id:
                item.setOpacity(visible*self.levelEdited_ovl_object.getLayoutAlpha(layout_id))

    def setScreenLayoutInteractible(self, layout_id: int):
        for item in self.gfx_view_level.scene().items():
            if isinstance(item, lib.widget.LevelTileItem):
                item.setInteractible(layout_id < 0 or item.layout.id == layout_id)
                item.setTrueShape(layout_id < 0)

    def loadEntities(self):
        if not self.checkbox_entities_enable.isChecked(): return
        isGFX = self.checkbox_entities_gfxEnable.isChecked()
        entities = self.levelEdited_ovl_object.entities
        if not hasattr(entities, "coords"): return
        self.field_level_entities_coords_slot.setRange(0, len(entities.slots.entityList)-1) # prevent using inexistant slots
        
        entityPrels_enemy = [] # list of enemy preloads
        if isGFX:
            for prel in entities.prels.entityList[:-1]:
                if prel["kind"] == 0x03:
                    entityPrels_enemy.append(prel)
            entityPrels_enemy = sorted(entityPrels_enemy, key=lambda x: x["id"])
            kind_enemy = [k for k,v in self.gamedat.entityNames.items() if v[0] == "Enemy"][0]
        for i in range(1, len(entities.coords.entityList[:-1])):
            entityCoord = entities.coords.entityList[i]
            try:
                entitySlot = entities.slots.entityList[entityCoord["slot"]]
                entitySlot_names = entities.slots.nameList[entityCoord["slot"]]
            except IndexError as e:
                entitySlot_names = {
                "flag": "Undefined",
                "kind": "Undefined",
                "subkind": "Undefined",
                "role": "Undefined",
                "modifier": "Undefined",
                "unk5": "Undefined",
                "unk6": "Undefined",
                "unk7": "Undefined",
                "unk8": "Undefined",
                "unk9": "Undefined",
                "unkA": "Undefined",
                "unkB": "Undefined"
                }
                print(f"Entity slot {entityCoord["slot"]} did not load correclty. Slot may not exist in slot definitions.")
                print(e)
            oam_index = 0
            if isGFX and entitySlot_names["kind"] == "Enemy": # WIP hacky way to guess enemy gfx
                enemies_list = [] # list of enemies before this entity that use unique oam indexes
                entitylist = sorted(entities.slots.entityList, key=lambda x: x["subkind"])
                for entity in entitylist:
                    if entity == entitySlot: break
                    if entity["kind"] == kind_enemy and not (entity["subkind"] == entitySlot["subkind"] or any(entity["subkind"] == prev["subkind"] for prev in enemies_list)):
                        enemies_list.append(entity)
                if len(enemies_list) < len(entityPrels_enemy):
                    # This only works if preload and slots list enemies in the same order (this is attempted via sorting by subkind/id)
                    oam_index = entityPrels_enemy[len(enemies_list)]["id"]
                else:
                    print(f"Invalid enemy graphics requested by entity {i}")
            self.gfx_view_level.scene().addItem(
                lib.widget.LevelEntityItem(
                    parentView=self.gfx_view_level,
                    coordIndex=i,
                    coord=entityCoord,
                    slot=entitySlot,
                    slotnames=entitySlot_names,
                    displayBase=self.displayBase,
                    alphanumeric=self.displayAlphanumeric,
                    graphicItems=self.OAM_processFrame(["obj_dat.bin", oam_index], 0)["items"] if isGFX else []
                )
            )

    def loadLevel(self):
        if self.dropdown_level_area.currentIndex() == -1:
            QtWidgets.QMessageBox.warning(
                self,
                "Load Failed",
                "A level must be selected before loading it."
            )
            return
        self.button_level_save.setDisabled(True)
        print("Load level")
        if self.levelEdited_object == None:
            if self.openLevel() == 1:
                return
        if self.levelEdited_ovl_object == None:
            print("cannot load empty level data!")
            return
        self.loadScreenLayouts()
        self.button_level_export.setEnabled(True)
        self.field_level_subarea_id.setEnabled(True)
        self.lineedit_level_tilesetName.setEnabled(True)
        file = self.levelEdited_object
        level = file.levels[self.dropdown_level_type.currentIndex()]
        print(f"level offset: {file.level_offset_rom:02X}")
        print(f"gfx offset: {file.gfx_offset_rom:02X}")
        print(f"pal offset: {file.pal_offset_rom:02X}")
        print(f"leveldata size: {len(file.data[file.level_offset_rom:file.gfx_offset_rom])}")
        offsets = set()
        if level == file.level:
            if file.gfx_offset_attr == 0x80: # if compressed
                gfx_data = ndspy.lz10.decompress(file.data[file.gfx_offset_rom:file.pal_offset_rom])
            else:
                gfx_data = file.data[file.gfx_offset_rom:file.pal_offset_rom]
            gfx_table = lib.graphic.GraphicsTable(gfx_data, start=file.gfx_offset_rom, end=file.pal_offset_rom)

            pal_sec = lib.level.PaletteSection(file.data[file.pal_offset_rom:], file.pal_offset_attr == 0x80)
            for o in self.levelEdited_ovl_object.map_tilesetOffset.layout:
                offsets.update(o)
        elif level == file.level_radar:
            if self.rom.filenames.idOf("elf.bin") != None: # ZX
                file_radar = self.rom.files[self.rom.filenames.idOf("elf.bin")]
            else: # ZXA
                file_radar = self.rom.files[self.rom.filenames.idOf("ls_map_def.bin")]
            pointergfx = int.from_bytes(file_radar[0x04:0x08], 'little')
            pointerpal = int.from_bytes(file_radar[0x08:0x0C], 'little')
            gfx_table = lib.graphic.GraphicsTable(file_radar[pointergfx:], start=pointergfx, end=pointerpal)
            pal_sec = lib.level.PaletteSection(file_radar[pointerpal:], False)
            offsets.add(None) #TILESET_OFFSET_RADAR
        else:
            print("invalid level type!")
            return
        self.loadTilesets(gfx_table, pal_sec, offsets)
        self.gfx_view_level.scene().clear()
        #if self.gfx_view_tileset.metaTiles == []:
        #    return
        self.loadScreens(file, level)
        self.loadEntities()
        if self.checkbox_level_fitInView.isChecked():
            self.gfx_view_level.fitInView2()

    def loadTweaks(self):
        for i in range(self.tabs_tweaks.count()):
            page = self.tabs_tweaks.widget(i)
            for widget in page.findChildren(QtWidgets.QWidget):
                widget.deleteLater() # delete previously generated widgets
        if self.gamedat.tweaks == {}: return
        arm9_bin = self.arm9_decompressed.save()
        for category in self.gamedat.tweaks:
            field_parent: QtWidgets.QWidget = getattr(self, f"page_tweaks_{category.lower()}")
            for tweak in self.gamedat.tweaks[category]:
                tweak_data = self.gamedat.tweaks[category][tweak]
                field_name = f"field_{category}_{tweak}"
                bitCount = tweak_data[1]*8
                setattr(self, field_name, lib.widget.LabeledSpinBox(field_parent, labelText=f"{tweak.split("_")[-1]} ({"" if tweak_data[2] else "u"}int{bitCount})", isInt=True))
                field: lib.widget.LabeledSpinBox = getattr(self, field_name)
                field.set_numfill(tweak_data[1]*2)
                if tweak_data[2]:
                    field.setRange(-(2**(bitCount-1)), 2**(bitCount-1)-1)
                else:
                    field.setRange(0, 2**(bitCount))
                field.isMainCode = tweak_data[0] < self.rom.arm9RamAddress+len(arm9_bin)
                field.model = None if field.isMainCode else tweak.split("_")[0]
                if field.isMainCode:
                    tweak_addr = tweak_data[0] - self.rom.arm9RamAddress
                    tweak_val = int.from_bytes(arm9_bin[tweak_addr:tweak_addr+tweak_data[1]], 'little', signed=tweak_data[2])
                else:
                    overlay = self.rom.loadArm9Overlays([tweak_data[3]])[tweak_data[3]]
                    tweak_addr = tweak_data[0] - overlay.ramAddress
                    tweak_val = int.from_bytes(overlay.data[tweak_addr:tweak_addr+tweak_data[1]], 'little', signed=tweak_data[2])
                field.setValue(tweak_val)
                field.hide()
                field_parent.layout().addWidget(field)


    def tweakTargetCall(self):
        if self.dropdown_tweak_target.currentIndex() == 0:
            for widget in self.page_tweaks_physics.findChildren(lib.widget.LabeledSpinBox):
                if widget.isMainCode:
                    widget.show()
                else:
                    widget.hide()
        else:
            for widget in self.page_tweaks_physics.findChildren(lib.widget.LabeledSpinBox):
                if widget.isMainCode:
                    widget.hide()
                else:
                    if self.dropdown_tweak_target.currentText().find(widget.model) != -1:
                        widget.show()
                    else:
                        widget.hide()

    def treeBaseUpdate(self, tree: lib.widget.EditorTree):
        for e in tree.findItems("", QtCore.Qt.MatchFlag.MatchContains | QtCore.Qt.MatchFlag.MatchRecursive):
            for t in range(e.columnCount()):
                text = e.text(t)
                text_header = tree.headerItem().text(t).lower()
                if any(char.isdigit() for char in text) and text.replace("{", "").replace("}", "").isalnum():
                    if not "file id" in text_header:
                        value = lib.datconv.strToNum(text, self.displayBase_old)
                        newtext = lib.datconv.numToStr(value, self.displayBase, self.displayAlphanumeric)
                        zerofill = 8 if "address" in text_header else 0
                        e.setText(t, newtext.zfill(zerofill))

    def reloadCall(self, level: int=0): # Reload all reloadable content
        if hasattr(self.rom, "name"):
            #print("reloadlevel " + str(level))
            if level == 0: #reload only necessary
                self.treeBaseUpdate(self.tree_arm9)
                self.treeBaseUpdate(self.tree_arm9Ovltable)
                self.treeBaseUpdate(self.tree_arm7)
                self.treeBaseUpdate(self.tree_arm7Ovltable)
                self.treeBaseUpdate(self.tree_patches)
                # since there is no treeCall, update the size label manually
                if not "N/A" in self.label_file_size.text():# if it has a size value
                    val = self.label_file_size.text().split()[1]
                    self.label_file_size.setText(f"Size: {lib.datconv.strSetBase(val, self.displayBase_old, self.displayBase, self.displayAlphanumeric).zfill(0)} bytes")
            elif level == 1: #medium reload
                self.treeBaseUpdate(self.tree_arm9)
                self.treeBaseUpdate(self.tree_arm9Ovltable)
                self.treeBaseUpdate(self.tree_arm7)
                self.treeBaseUpdate(self.tree_arm7Ovltable)
                self.treeCall(addr_reset=True)
                self.patches_reload()
            else: #reload everything
                self.tree.setCurrentItem(None)
                self.field_address.setRange(0,0)
                self.treeArm9Update()
                self.treeArm7Update()
                self.treeSdatUpdate()
                self.treeUpdate()
                self.patches_reload()
            self.displayBase_old = self.displayBase

    def tabChangeCall(self):
        if self.rom == None: return
        if self.tabs.currentIndex() == self.tabs.indexOf(self.page_explorer):
            self.treeCall()

    def file_editor_show(self, mode: WidgetSets):
        # Hide all widgets from other modes
        for s in WidgetSets:
            if s != mode:
                for w in s.widgets:
                    w.hide()
        # Show widgets specific to this mode
        for w in mode.widgets:
            w.show()
        # case-specific code
        if mode in [WidgetSets.GRAPHICS, WidgetSets.FONT, WidgetSets.PANM]:
            self.file_content_gfx.fitInView2()

    def load_viewImage(self):
        dialog = QtWidgets.QFileDialog(
                self,
                "Load image to overwrite view",
                "",
                "Image (*.bmp);;All Files (*)",
                options=QtWidgets.QFileDialog.Option.DontUseNativeDialog,
                )
        if dialog.exec():
            pixmap = self.file_content_gfx._graphic.pixmap()
            pixmap.load(dialog.selectedFiles()[0])
            self.file_content_gfx._graphic.setPixmap(pixmap)
            QtWidgets.QMessageBox.information(
                self,
                "Import Status",
                "Image loaded!"
            )

    def save_viewImage(self):
        dialog = QtWidgets.QFileDialog(
                self,
                "Save view to image",
                "",
                "Image (*.bmp);;All Files (*)",
                options=QtWidgets.QFileDialog.Option.DontUseNativeDialog,
                )
        dialog.setLabelText(QtWidgets.QFileDialog.DialogLabel.Accept, "Save")
        if dialog.exec():
            path = dialog.selectedFiles()[0]
            if path.split("/")[-1].find(".") == -1:
                path += ".bmp"
            print(path)
            self.file_content_gfx._graphic.pixmap().save(path)
            QtWidgets.QMessageBox.information(
                self,
                "Export Status",
                "Image saved to disk!"
            )

    def save_filecontent(self): #Save to virtual ROM
        file_id = int(self.tree.currentItem().text(0))
        if self.displayConvAction.isChecked():
            if self.fileDisplayState == "Dialogue": # dialogue names are handled in a separate function
                if self.dropdown_textindex.isEnabled():
                    self.fileEdited_object.text_list[self.dropdown_textindex.currentIndex()] = self.file_content_text.toPlainText()
                    #dialog.text_id_list = 
                    self.rom.files[file_id] = self.fileEdited_object.toBytes()
                else: # forced dialogue state 
                    self.rom.files[file_id][self.relative_address:self.relative_address+0x1FFF] = lib.dialogue.DialogueFile.textToBin(self.file_content_text.toPlainText(), self.file_content_text.charmap)
            elif self.fileDisplayState == "Graphics":
                save_data = lib.datconv.qtToBin(self.file_content_gfx._graphic.pixmap().toImage(),
                                                algorithm=list(lib.datconv.CompressionAlgorithmEnum)[self.dropdown_gfx_depth.currentIndex()],
                                                tileWidth=self.tile_width, tileHeight=self.tile_height)
                w.rom.files[file_id][self.relative_address:self.relative_address+len(save_data)] = save_data
                if self.dropdown_gfx_palette.currentIndex() == -1: # if palette from ROM
                    header_index = self.dropdown_gfx_subindex.currentIndex()
                    if isinstance(self.fileEdited_object, lib.graphic.File):
                        section = lib.graphic.GraphicSection.fromParent(self.fileEdited_object, self.dropdown_gfx_index.currentIndex())
                    elif isinstance(self.fileEdited_object, lib.graphic.GraphicSection):
                        section = self.fileEdited_object
                    offset = section.graphicHeaders[header_index].offset_start+0xc+section.graphicHeaders[header_index].palette_offset
                    w.rom.files[file_id][offset:offset+section.graphicHeaders[header_index].palette_size] = lib.datconv.ARGB32_to_BGR15(self.gfx_palette[section.graphicHeaders[header_index].unk13 & 0xf0:]) # save to ROM
            elif self.fileDisplayState == "OAM":
                if self.tabs_oam.currentWidget()==self.page_oam_frames:
                    if -1 in [self.dropdown_oam_entry.currentIndex(),  self.dropdown_oam_objFrame.currentIndex(),
                              self.dropdown_oam_obj.currentIndex()]:
                        print("no valid object to save!")
                        return
                    section = self.fileEdited_object.oamsec
                    frame = section.frameTable[self.fileEdited_object.frameIndex]
                    save_data = bytearray()
                    obj_offset_base = self.fileEdited_object.oamsec.frameTable_offset + frame[0]
                    is3D = False
                    try:
                        if self.fileEdited_object.frameIndex < len(self.fileEdited_object.oamsec.frameTable)-1:
                            #print(frame[0]+frame[1]*0x06, "vs", self.fileEdited_object.oamsec.frameTable[self.fileEdited_object.frameIndex+1][0])
                            assert frame[0]+frame[1]*0x06 == self.fileEdited_object.oamsec.frameTable[self.fileEdited_object.frameIndex+1][0]
                        else:
                            obj_offset_end = obj_offset_base + frame[1]*0x06
                            #print(self.fileEdited_object.oamsec.data[obj_offset_end:self.fileEdited_object.oamsec.header_items[1]].hex())
                            #print(obj_offset_end, "vs", self.fileEdited_object.oamsec.header_items[1])
                            assert obj_offset_end <= self.fileEdited_object.oamsec.header_items[1]
                        is3D = True
                    except AssertionError:
                        pass
                    for obj_index in range(len(self.fileEdited_object.objs)):
                        if is3D:
                            offset = section.frameTable_offset + frame[0] + obj_index*0x06
                            obj = lib.oam.Object3D(section.data[offset:offset+0x06])
                            if obj_index == self.dropdown_oam_obj.currentIndex(): # current changes
                                obj.tileId = self.field_objTileId.value()
                                obj.tileId_add = self.field_objTileId.value() & 0xFF00
                                obj.flip_h = self.checkbox_objFlipH.isChecked()
                                obj.flip_v = self.checkbox_objFlipV.isChecked()
                                obj.heightIndex = self.slider_obj3DHeightIndex.sl.value()
                                obj.tile_width_index = self.slider_obj3DTileWidth.sl.value()
                                obj.x = self.field_objX.value()
                                obj.y = self.field_objY.value()
                            else: # cached changes
                                obj = self.fileEdited_object.objs[obj_index]
                        else:
                            offset = section.frameTable_offset + frame[0] + obj_index*0x04
                            obj = lib.oam.Object(section.data[offset:offset+0x04])
                            if obj_index == self.dropdown_oam_obj.currentIndex(): # current changes
                                obj.tileId = self.field_objTileId.value()
                                obj.tileId_add = self.field_objTileId.value() & 0x300
                                obj.flip_h = self.checkbox_objFlipH.isChecked()
                                obj.flip_v = self.checkbox_objFlipV.isChecked()
                                obj.sizeIndex = self.slider_objSizeIndex.sl.value()
                                obj.shape = self.buttonGroup_oam_objShape.checkedId()
                                obj.x = self.field_objX.value()
                                obj.y = self.field_objY.value()
                            else: # cached changes
                                obj = self.fileEdited_object.objs[obj_index]
                        save_data += obj.toBytes()
                    offset2 = section.offset_start + section.frameTable_offset + frame[0]
                    offset2_end = offset2+frame[1]*obj.SIZE
                    w.rom.files[file_id][offset2:offset2_end] = save_data
                    objCountDelta = len(self.fileEdited_object.objs) - frame[1]
                    if objCountDelta != 0:
                        offset3 = section.offset_start + section.frameTable_offset + self.dropdown_oam_objFrame.currentIndex()*0x04 # go to current index in frameTable
                        w.rom.files[file_id][offset3+0x02:offset3+0x03] = int.to_bytes(len(self.fileEdited_object.objs), 1, 'little') # update header obj count
                        for i in range(offset3+0x04, section.offset_start + section.frameTable_offset + section.frameTable_size, 0x04): # for all later entries in frameTable
                            #print(objCountDelta*obj.SIZE, w.rom.files[file_id][i:i+0x02].hex())
                            w.rom.files[file_id][i:i+0x02] = int.to_bytes(int.from_bytes(w.rom.files[file_id][i:i+0x02], 'little')+objCountDelta*obj.SIZE, 2, 'little') # update header obj offset
                        for i in range(1, len(section.header_items)): # section pointers from anim
                                section.header_items[i] += objCountDelta*obj.SIZE
                        w.rom.files[file_id][section.offset_start:section.offset_start+section.header_size] = section.headerToBytes() # update section header pointers
                        for i in range(self.dropdown_oam_entry.currentIndex()+1, len(self.fileEdited_object.address_list)): # file
                            self.fileEdited_object.address_list[i][0] += objCountDelta*obj.SIZE
                        self.fileEdited_object.fileSize += objCountDelta*obj.SIZE
                        w.rom.files[file_id][:self.fileEdited_object.header_size] = self.fileEdited_object.headerToBytes() # update file header pointers
                elif self.tabs_oam.currentWidget()==self.page_oam_anims: # todo: make it work on diff anim frame count
                    if -1 in [self.dropdown_oam_entry.currentIndex(), self.dropdown_oam_anim.currentIndex(),
                            self.dropdown_oam_animFrame.currentIndex()]:
                        print("no valid animation data to save!")
                        return
                    section: lib.oam.OAMSection = self.fileEdited_object.oamsec
                    anim: lib.oam.Animation = self.fileEdited_object.oamsec_anim
                    isDurationfix = self.dropdown_oam_animFrame.currentIndex() > 0 and self.field_oam_animFrameDuration.value() >= 0xFE
                    if isDurationfix:
                        if self.field_oam_animFrameDuration.value() == 0xFE:
                            self.field_oam_animFrameId.setValue(self.dropdown_oam_animFrame.currentIndex()) # loop to current index neutralizes the loop
                        elif self.field_oam_animFrameDuration.value() == 0xFF:
                            self.field_oam_animFrameDuration.setValue(0)
                    anim.isLooping = self.checkbox_oam_animLoop.isChecked()
                    anim.loopStart = self.field_oam_animLoopStart.value()
                    anim.frames[self.dropdown_oam_animFrame.currentIndex()] = [
                        self.field_oam_animFrameId.value(),
                        self.field_oam_animFrameDuration.value()
                    ]
                    if isDurationfix:
                        print(f"while saving, special duration was found in frame {self.dropdown_oam_animFrame.currentIndex()} of animation and frame was modified to match expected duration")
                    save_data = anim.toBytes()
                    save_offset = section.offset_start+section.animTable_offset+anim.frames_offset
                    save_offset_end = save_offset+anim.oldFrameCount*anim.FRAME_SIZE
                    print(save_data.hex(), w.rom.files[file_id][save_offset:save_offset_end].hex())
                    w.rom.files[file_id][save_offset:save_offset_end] = save_data
                    anim_SizeDelta = (len(anim.frames) - anim.oldFrameCount)*anim.FRAME_SIZE
                    #delta_size = frameCountDelta*anim.FRAME_SIZE
                    if anim_SizeDelta != 0:
                        offset = section.offset_start + section.animTable_offset + self.dropdown_oam_anim.currentIndex()*section.ANIMTABLE_PTR_SIZE
                        for i in range(offset+section.ANIMTABLE_PTR_SIZE, section.offset_start + section.animTable_offset + section.animTable_size, section.ANIMTABLE_PTR_SIZE):
                            #print(animSizeDelta, w.rom.files[file_id][i:i+section.ANIMTABLE_PTR_SIZE].hex())
                            w.rom.files[file_id][i:i+section.ANIMTABLE_PTR_SIZE] = int.to_bytes(int.from_bytes(w.rom.files[file_id][i:i+section.ANIMTABLE_PTR_SIZE], 'little')+anim_SizeDelta, section.ANIMTABLE_PTR_SIZE, 'little') # update table anim offset
                        # pad the end of animation data
                        if len(section.header_items) == 4:
                            offset_fullAnim_end = section.offset_start + section.header_items[2]
                        else:
                            offset_fullAnim_end = section.offset_end
                        anim_fullData = w.rom.files[file_id][section.offset_start + section.header_items[1]:offset_fullAnim_end+anim_SizeDelta]
                        padding_oldSize = len(anim_fullData)
                        anim_fullData = anim_fullData.rstrip(b'\x00') # remove padding from size
                        padding_oldSize -= len(anim_fullData)
                        padding = bytearray((-len(anim_fullData)) & (0x04-1)) # calculate new padding
                        w.rom.files[file_id][offset_fullAnim_end-padding_oldSize+anim_SizeDelta:offset_fullAnim_end+anim_SizeDelta] = padding
                        fullAnim_SizeDelta = anim_SizeDelta + len(padding) - padding_oldSize
                        print(anim_SizeDelta, len(padding), padding_oldSize)
                        # other pointers in section
                        for i in range(2, len(section.header_items)): # section pointers after animation (2+)
                                section.header_items[i] += fullAnim_SizeDelta
                        w.rom.files[file_id][section.offset_start:section.offset_start+section.header_size] = section.headerToBytes() # update section header pointers
                        # other pointers in file
                        for i in range(self.dropdown_oam_entry.currentIndex()+1, len(self.fileEdited_object.address_list)):
                            self.fileEdited_object.address_list[i][0] += fullAnim_SizeDelta
                        self.fileEdited_object.fileSize += fullAnim_SizeDelta
                        w.rom.files[file_id][:self.fileEdited_object.header_size] = self.fileEdited_object.headerToBytes() # update file header pointers
                    anim.oldFrameCount = len(anim.frames)
                # update data of oamsec
                self.fileEdited_object.oamsec = lib.oam.OAMSection(self.fileEdited_object, self.dropdown_oam_entry.currentIndex())
            elif self.fileDisplayState == "Palette Animation":
                self.fileEdited_object.anims[self.dropdown_panm_entry.currentIndex()].frames[self.dropdown_panm_frame.currentIndex()]\
                                = [self.field_panm_frameId.value(), self.field_panm_frameDuration.value()]
                self.fileEdited_object.anims[self.dropdown_panm_entry.currentIndex()].isLooping = self.checkbox_panm_loop.isChecked()
                self.fileEdited_object.anims[self.dropdown_panm_entry.currentIndex()].loopStart = self.field_panm_loopStart.value()
                self.fileEdited_object.palettes[self.dropdown_panm_entry.currentIndex()].colorSlot0 = self.field_panm_colorSlot0.value()
                self.fileEdited_object.palettes[self.dropdown_panm_entry.currentIndex()].colorSlot1 = self.field_panm_colorSlot1.value()

                for colorset_index in range(len(self.fileEdited_object.palettes[self.dropdown_panm_entry.currentIndex()].colorTable)):
                    self.fileEdited_object.palettes[self.dropdown_panm_entry.currentIndex()].colorTable[colorset_index] = \
                        self.gfx_palette[colorset_index*2:colorset_index*2+2]
                save_data = self.fileEdited_object.toBytes()
                #print(w.rom.files[file_id] == save_data)
                w.rom.files[file_id][:] = save_data

            elif self.fileDisplayState == "Font":
                save_data = lib.datconv.qtToBin(self.file_content_gfx._graphic.pixmap().toImage(),
                                                algorithm=lib.datconv.CompressionAlgorithmEnum.ONEBPP,
                                                tileWidth=self.tile_width, tileHeight=self.tile_height)
                w.rom.files[file_id][self.relative_address:self.relative_address+len(save_data)] = save_data
                w.rom.files[file_id][0x00:0x02] = bytearray(int.to_bytes(int(self.field_font_width.value()), 2, "little"))
                w.rom.files[file_id][0x02:0x04] = bytearray(int.to_bytes(int(self.field_font_height.value()), 2, "little"))
                i_space = self.tile_width*self.tile_height/8
                w.rom.files[file_id][0x04:0x08] = bytearray(int.to_bytes(int(i_space), 4, "little"))
                w.rom.files[file_id][0x08:0x0C] = bytearray(int.to_bytes(int(self.field_font_charCount.value()), 4, "little"))
                w.rom.files[file_id][0x0C:0x10] = bytearray(int.to_bytes(int(self.field_font_charCount.value()*i_space), 4, "little"))

            elif self.fileDisplayState == "VX":
                w.rom.files[file_id][0x04:0x08] = bytearray(int.to_bytes(int(self.field_vxHeader_length.value()), 4, "little"))
                w.rom.files[file_id][0x08:0x0C] = bytearray(int.to_bytes(int(self.field_vxHeader_width.value()), 4, "little"))
                w.rom.files[file_id][0x0C:0x10] = bytearray(int.to_bytes(int(self.field_vxHeader_height.value()), 4, "little"))
                w.rom.files[file_id][0x10:0x14] = bytearray(int.to_bytes(int(self.field_vxHeader_framerate.value()*0x10000), 4, "little")) #convert float to 16.16
                w.rom.files[file_id][0x14:0x18] = bytearray(int.to_bytes(int(self.field_vxHeader_quantizer.value()), 4, "little"))
                w.rom.files[file_id][0x18:0x1C] = bytearray(int.to_bytes(int(self.field_vxHeader_sampleRate.value()), 4, "little"))
                w.rom.files[file_id][0x1C:0x20] = bytearray(int.to_bytes(int(self.field_vxHeader_streamCount.value()), 4, "little"))
                w.rom.files[file_id][0x20:0x24] = bytearray(int.to_bytes(int(self.field_vxHeader_frameSizeMax.value()), 4, "little"))
                w.rom.files[file_id][0x24:0x28] = bytearray(int.to_bytes(int(self.field_vxHeader_audioExtraDataOffset.value()), 4, "little"))
                w.rom.files[file_id][0x28:0x2C] = bytearray(int.to_bytes(int(self.field_vxHeader_seekTableOffset.value()), 4, "little"))
                w.rom.files[file_id][0x2C:0x30] = bytearray(int.to_bytes(int(self.field_vxHeader_seekTableEntryCount.value()), 4, "little"))
            elif self.fileDisplayState == "Sound":
                return
        else:
            save_data = bytearray.fromhex(lib.datconv.strSetAlnum(self.file_content_text.toPlainText().replace(" ", "").replace("\n", ""), 16, True)) # force to alphanumeric for bytearray conversion
            w.rom.files[file_id][self.relative_address:self.relative_address+len(save_data)] = save_data
        #print(type(w.rom.files[file_id]))
        print("file changes saved")
        # fat is only recalculated when entire rom is saved, so it keeps outdated values
        self.button_file_save.setDisabled(True)
    
    def saveDialogueName(self):
        self.button_dialogueNames_save.setDisabled(True)
        addr = self.gamedat.arm9Addrs["dialogue names " + self.dropdown_dialogueNames_lang.currentText()]
        index = self.dropdown_dialogueNames.currentIndex()
        arm9_bin = self.arm9_decompressed.save()
        arm9_bin_old = arm9_bin[:]
        new_data = lib.dialogue.DialogueFile.textToBin(self.textEdit_dialogueNames.toPlainText(), self.textEdit_dialogueNames.charmap)
        new_data += bytearray(0x0C)
        arm9_bin[addr+index*0x0C:addr+index*0x0C+0x0C] = bytearray(new_data[:0x0C])
        if arm9_bin != arm9_bin_old:
            self.save_toARM9(arm9_bin)
        print("name saved!")

    def save_level(self):
        self.button_level_save.setDisabled(True)
        
        # find level file in rom
        if self.lineedit_level_tilesetName.text() != self.levelEdited_ovl_object.tilesetName:
            tilset_choice = QtWidgets.QMessageBox.warning(
            self,
            "Tileset conflict",
            "You are attempting to save the level with a different tileset!\nDo you want to save the current tile data to the new tileset file?\n(Selecting \"No\" will save the data to the original tileset file while associating the new tileset to this level)",
            QtWidgets.QMessageBox.StandardButton.Yes | QtWidgets.QMessageBox.StandardButton.No | QtWidgets.QMessageBox.StandardButton.Cancel
            )
            if tilset_choice == QtWidgets.QMessageBox.StandardButton.Yes:
                fileID_tileset = self.rom.filenames.idOf(self.lineedit_level_tilesetName.text())
            elif tilset_choice == QtWidgets.QMessageBox.StandardButton.No:
                fileID_tileset = self.rom.filenames.idOf(self.levelEdited_ovl_object.tilesetName)
            else:
                print("level save aborted.")
                return
        else:
            fileID_tileset = self.rom.filenames.idOf(self.lineedit_level_tilesetName.text())
        if hasattr(self.levelEdited_object, "level"):
            level_bin = bytearray(self.levelEdited_object.level.toBytes())
        else:
            level_bin = self.levelEdited_object.data[self.levelEdited_object.level_offset_rom:self.levelEdited_object.gfx_offset_rom]
        level_bin += bytearray((-len(level_bin)) & 3) # 4-byte padding
        gfx_bin = self.levelEdited_object.data[self.levelEdited_object.gfx_offset_rom:self.levelEdited_object.pal_offset_rom]
        gfx_bin += bytearray((-len(gfx_bin)) & 3)
        if self.levelEdited_object.entryCount == 7:
            pal_bin = self.levelEdited_object.data[self.levelEdited_object.pal_offset_rom:self.levelEdited_object.address_list[3][0]]
            pal_bin += bytearray((-len(pal_bin)) & 3)
            bin_03 = self.levelEdited_object.data[self.levelEdited_object.address_list[3][0]:self.levelEdited_object.address_list[4][0]]
            #bin_03 = ndspy.lz10.compress(bytearray(4))
            bin_03 += bytearray((-len(bin_03)) & 3)
            bin_04 = self.levelEdited_object.data[self.levelEdited_object.address_list[4][0]:self.levelEdited_object.address_list[5][0]]
            bin_04 += bytearray((-len(bin_04)) & 3)
            bin_05 = self.levelEdited_object.data[self.levelEdited_object.address_list[5][0]:self.levelEdited_object.address_list[6][0]]
            bin_05 += bytearray((-len(bin_05)) & 3)
            if hasattr(self.levelEdited_object, "level_radar"):
                bin_06 = bytearray(self.levelEdited_object.level_radar.toBytes())
            else:
                bin_06 = self.levelEdited_object.data[self.levelEdited_object.address_list[6][0]:]
            bin_06 += bytearray((-len(bin_06)) & 3)

        if self.levelEdited_object.entryCount == 7:
            self.rom.files[fileID_tileset][self.levelEdited_object.address_list[6][0]:] = bin_06
            self.rom.files[fileID_tileset][self.levelEdited_object.address_list[5][0]:self.levelEdited_object.address_list[6][0]] = bin_05
            self.rom.files[fileID_tileset][self.levelEdited_object.address_list[4][0]:self.levelEdited_object.address_list[5][0]] = bin_04
            self.rom.files[fileID_tileset][self.levelEdited_object.address_list[3][0]:self.levelEdited_object.address_list[4][0]] = bin_03
            self.rom.files[fileID_tileset][self.levelEdited_object.pal_offset_rom:self.levelEdited_object.address_list[3][0]] = pal_bin
        self.rom.files[fileID_tileset][self.levelEdited_object.gfx_offset_rom:self.levelEdited_object.pal_offset_rom] = gfx_bin
        self.rom.files[fileID_tileset][self.levelEdited_object.level_offset_rom:self.levelEdited_object.gfx_offset_rom] = level_bin

        self.levelEdited_object.gfx_offset_rom = self.levelEdited_object.level_offset_rom + len(level_bin)
        self.levelEdited_object.pal_offset_rom = self.levelEdited_object.gfx_offset_rom + len(gfx_bin)
        if self.levelEdited_object.entryCount == 7:
            self.levelEdited_object.address_list[3][0] = self.levelEdited_object.pal_offset_rom + len(pal_bin)
            self.levelEdited_object.address_list[4][0] = self.levelEdited_object.address_list[3][0] + len(bin_03)
            self.levelEdited_object.address_list[5][0] = self.levelEdited_object.address_list[4][0] + len(bin_04)
            self.levelEdited_object.address_list[6][0] = self.levelEdited_object.address_list[5][0] + len(bin_05)
        self.levelEdited_object.fileSize = len(self.rom.files[fileID_tileset])
        self.rom.files[fileID_tileset][:self.levelEdited_object.level_offset_rom] = self.levelEdited_object.headerToBytes()
        # Overlay
        print("Saving overlay")
        fileID_overlay = int(self.dropdown_level_area.currentText())
        self.levelEdited_ovl_object.subarea_id = self.field_level_subarea_id.value()
        self.levelEdited_ovl_object.tilesetName = self.lineedit_level_tilesetName.text()
        overlay_bin = self.levelEdited_ovl_object.toBytes()
        overlay_og = self.rom.loadArm9Overlays([fileID_overlay])[fileID_overlay]
        # Overlay object expects data to be in its original state (compressed if flags & 1), so flags is set to 0
        overlay = ndspy.code.Overlay(overlay_bin,
                                    ramAddress=overlay_og.ramAddress,#lib.datconv.strToNum(self.tree_arm9Ovltable.topLevelItem(fileID_overlay).text(1), self.displayBase),#
                                    ramSize=len(overlay_bin),#lib.datconv.strToNum(self.tree_arm9Ovltable.topLevelItem(fileID_overlay).text(4), self.displayBase),#
                                    bssSize=overlay_og.bssSize,#lib.datconv.strToNum(self.tree_arm9Ovltable.topLevelItem(fileID_overlay).text(5), self.displayBase),#
                                    staticInitStart=overlay_og.staticInitStart,#lib.datconv.strToNum(self.tree_arm9Ovltable.topLevelItem(fileID_overlay).text(6), self.displayBase),#
                                    staticInitEnd=overlay_og.staticInitEnd,#lib.datconv.strToNum(self.tree_arm9Ovltable.topLevelItem(fileID_overlay).text(7), self.displayBase),#
                                    fileID=fileID_overlay,
                                    compressedSize=overlay_og.compressedSize,#lib.datconv.strToNum(self.tree_arm9Ovltable.topLevelItem(fileID_overlay).text(3), self.displayBase),#
                                    flags=0)
        self.rom.files[fileID_overlay] = overlay.save(compress=True)
        self.rom.arm9OverlayTable[fileID_overlay*0x20:(fileID_overlay+1)*0x20] = ndspy.code.saveOverlayTable({fileID_overlay: overlay}) # update table with new compressed overlay size
        print(f"Level data {self.dropdown_level_area.currentText()} has been saved!")
        self.levelEdited_object = lib.level.File(self.rom.files[fileID_tileset]) # update data
        #self.levelEdited_ovl_object = lib.level.Overlay(self.rom.files[fileID_overlay])
        #print(f"{len(self.rom.files[fileID_tileset][self.levelEdited_object.level_offset_rom:self.levelEdited_object.gfx_offset_rom])} {self.levelEdited_object.level_offset_rom}")
        #print(f"{len(self.rom.files[fileID_tileset][self.levelEdited_object.gfx_offset_rom:self.levelEdited_object.pal_offset_rom])} {self.levelEdited_object.gfx_offset_rom}")
        #print(f"{len(self.rom.files[fileID_tileset][self.levelEdited_object.pal_offset_rom:])} {self.levelEdited_object.pal_offset_rom}")

    def save_tweaks(self):
        if self.gamedat.tweaks == {}: 
            print("No supported tweaks for current game!")
            return
        arm9_bin = self.arm9_decompressed.save()
        arm9_bin_old = arm9_bin[:]
        overlay_list = [None]*self.tree_arm9Ovltable.topLevelItemCount()
        for category in self.gamedat.tweaks:
            print(category)
            for tweak in self.gamedat.tweaks[category]:
                print("\t"+tweak)
                tweak_data: list = self.gamedat.tweaks[category][tweak]
                tweak_val: int = None
                field_name = f"field_{category}_{tweak}"
                field: lib.widget.LabeledSpinBox = getattr(self, field_name)
                tweak_val = field.value()
                if tweak_val is not None:
                    if field.isMainCode:
                        tweak_addr = tweak_data[0] - self.rom.arm9RamAddress
                        arm9_bin[tweak_addr:tweak_addr+tweak_data[1]] = int.to_bytes(tweak_val, tweak_data[1], 'little', signed=tweak_data[2])
                    else:
                        if overlay_list[tweak_data[3]] == None:
                            overlay = self.rom.loadArm9Overlays([tweak_data[3]])[tweak_data[3]]
                            overlay_list[tweak_data[3]] = [overlay, overlay.data[:]] # changed, unchanged
                        else:
                            overlay = overlay_list[tweak_data[3]][0]
                        tweak_addr = tweak_data[0] - overlay.ramAddress
                        overlay.data[tweak_addr:tweak_addr+tweak_data[1]] = int.to_bytes(tweak_val, tweak_data[1], 'little', signed=tweak_data[2])
        for ovl_arr in overlay_list:
            if ovl_arr is None: continue
            if ovl_arr[0].data != ovl_arr[1]: # if data was changed
                overlay = ndspy.code.Overlay( # re-initialize the entire thing because data changed
                    ovl_arr[0].data,
                    ramAddress=ovl_arr[0].ramAddress,
                    ramSize=len(ovl_arr[0].data),
                    bssSize=ovl_arr[0].bssSize,
                    staticInitStart=ovl_arr[0].staticInitStart,
                    staticInitEnd=ovl_arr[0].staticInitEnd,
                    fileID=ovl_arr[0].fileID,
                    compressedSize=ovl_arr[0].compressedSize,
                    flags=0
                )
                #print(ovl_arr[1][0x02187F48-overlay.ramAddress:0x02187F48-overlay.ramAddress+0x04].hex())
                #print(overlay.data[0x02187F48-overlay.ramAddress:0x02187F48-overlay.ramAddress+0x04].hex())
                #print(self.rom.files[overlay.fileID].hex())
                print(len(self.rom.files[overlay.fileID]))
                self.rom.files[overlay.fileID] = bytearray(overlay.save(compress=True)) # saving modified data doesn't actually work in-game??
                print(len(self.rom.files[overlay.fileID]))
                #print(self.rom.files[overlay.fileID].hex())
        if arm9_bin != arm9_bin_old:
            self.save_toARM9(arm9_bin)
        print("This game's supported tweaks have been saved!")
        

    def patch_checkboxUpdate(self):
        self.tree_patches.blockSignals(True)
        tree_list = self.tree_patches.findItems("", QtCore.Qt.MatchFlag.MatchContains | QtCore.Qt.MatchFlag.MatchRecursive)
        for item_i, item in enumerate(tree_list):# Iterate through patch groups
            if item.childCount() != 0:
                if item.checkState(0) != self.tree_patches_checkboxes[item_i]: # if checkstate changed
                    if item.checkState(0) != QtCore.Qt.CheckState.PartiallyChecked:
                        for child_i in range(item.childCount()): # update children
                            item.child(child_i).setCheckState(0, item.checkState(0))
                else: # update according to children
                    subPatchMatches = 0
                    for child_i in range(item.childCount()):
                        if item.child(child_i).checkState(0) == QtCore.Qt.CheckState.Checked:
                            subPatchMatches += 1
                    if subPatchMatches == item.childCount(): # Check for already applied patches
                            item.setCheckState(0, QtCore.Qt.CheckState.Checked)
                    elif subPatchMatches > 0:
                        item.setCheckState(0, QtCore.Qt.CheckState.PartiallyChecked)
                    else:
                        item.setCheckState(0, QtCore.Qt.CheckState.Unchecked)
        for item_i, item in enumerate(tree_list):# Iterate through all patches
            self.tree_patches_checkboxes[item_i] = item.checkState(0) #and update checkbox state list
        self.tree_patches.blockSignals(False)
        return tree_list

    def patch_game(self):# Currently a workaround to having no easy way of writing directly to any address in the ndspy rom object
        #print("call")
        # format 1 = [Address, Name, Type, OGData, NewData]
        # format 2 (with subpatch) = [Name, Type, [Address, Name, OGData, NewData]]
        self.button_patches_apply.setDisabled(True)
        self.progressShow()
        rom_patched = bytearray(self.rom.save()) # Create temporary ROM to write patch to
        arm9_bin = self.arm9_decompressed.save()
        arm9_bin_old = arm9_bin[:]
        patch_list = [] # create a list of patch data that corresponds to tree items
        self.progressUpdate(0, "Loading patch data", False)
        for patch in self.gamedat.patches: # create a patch list with a consistent format
            if isinstance(patch[2], tuple):
                patch_list.append(['N/A', patch[0], patch[1], 'N/A', 'N/A'])
                for subPatch in patch:
                    if isinstance(subPatch, tuple):
                        patch_list.append([subPatch[0], subPatch[1], "Patch Segment", subPatch[2], subPatch[3]])
            else:
                patch_list.append(patch)

        tree_list = self.patch_checkboxUpdate()
        self.progressUpdate(33, "Unapplying disabled patches", False)
        for item_i, item in enumerate(tree_list):# Go through unchecked ones first
            if (item.checkState(0) == QtCore.Qt.CheckState.Unchecked):
                # Revert patch
                if item.childCount() == 0: # if not a patch group
                    newData = bytes.fromhex(patch_list[item_i][3])
                    patchType = item.text(3)
                    if item.parent() != None:
                        patchType = item.parent().text(3)
                    if patchType.lower() == "arm9":
                        arm9_bin[patch_list[item_i][0]:patch_list[item_i][0]+len(newData)] = newData
                    else:
                        rom_patched[patch_list[item_i][0]:patch_list[item_i][0]+len(newData)] = newData # write og data

        self.progressUpdate(66, "Applying enabled patches", False)
        for item_i, item in enumerate(tree_list):# Then through active patches
            if (item.checkState(0) == QtCore.Qt.CheckState.Checked):
                # Apply patch
                if item.childCount() == 0: # if not a patch group
                    newData = patch_list[item_i][4]
                    for s in range(len(patch_list[item_i][4])):
                        if newData[s] == "-":
                            newData = newData[:s] + patch_list[item_i][3][s] + newData[s+1:] # replace '-' with og data
                    newData = bytes.fromhex(newData)
                    patchType = item.text(3)
                    if item.parent() != None:
                        patchType = item.parent().text(3)
                    if patchType.lower() == "arm9":
                        arm9_bin[patch_list[item_i][0]:patch_list[item_i][0]+len(newData)] = newData
                    else:
                        rom_patched[patch_list[item_i][0]:patch_list[item_i][0]+len(newData)] = newData # write patch data

        self.progressUpdate(75, "Writing to ROM", False)
        self.rom = ndspy.rom.NintendoDSRom(rom_patched)# update the editor with patched ROM
        self.progressUpdate(90, "Writing to ARM9", False)
        if arm9_bin != arm9_bin_old:
            self.save_toARM9(arm9_bin)
            self.progressHide()
        else: # no changes!
            self.progressHide()
            QtWidgets.QMessageBox.information(
                self,
                "Patching Status",
                "No changes to save!"
            )

    def save_toARM9(self, data: bytes):
        print(f"ARM9 len before: {len(self.rom.arm9)}")
        self.arm9_decompressed = ndspy.code.MainCodeFile(data, self.rom.arm9RamAddress, self.arm9_decompressed.codeSettingsOffs)
        self.rom.arm9 = self.arm9_decompressed.save(compress=True)
        print(f"ARM9 len after: {len(self.rom.arm9)}")

    # Draw contents of tile viewer
    def draw_tilesQImage_fromBytes(self, view: lib.widget.GFXView, data: bytearray, algorithm=lib.datconv.CompressionAlgorithmEnum.ONEBPP,  grid: bool=True):
        #print("draw")
        tile_size = int((self.tile_width*self.tile_height)*algorithm.depth/8) # size in bytes
        gfx = lib.datconv.binToQt(data[:tile_size*self.tiles_per_row*self.tiles_per_column],
                                palette=self.gfx_palette, algorithm=algorithm,
                                tilesPerRow=self.tiles_per_row, tilesPerColumn=self.tiles_per_column,
                                tileWidth=self.tile_width, tileHeight=self.tile_height)
        view._graphic.setPixmap(QtGui.QPixmap.fromImage(gfx, QtCore.Qt.ImageConversionFlag.NoFormatConversion)) # overwrite current canvas with new one
        if grid:
            view.createGrid(self.tile_width, self.tile_height)

    def exportLevelCall(self):
        dialog_formatSelect = QtWidgets.QDialog(self)
        dialog_formatSelect.setWindowTitle("Choose export operation")
        dialog_formatSelect.setLayout(QtWidgets.QGridLayout())
        dropdown_formatSelect = QtWidgets.QComboBox(dialog_formatSelect)
        dropdown_formatSelect.addItems(["Loaded Tilesets", "Active Layouts"])
        button_OK = QtWidgets.QPushButton("OK", dialog_formatSelect)
        button_OK.pressed.connect(lambda: dialog_formatSelect.close())
        button_OK.pressed.connect(lambda: dialog_formatSelect.setResult(1))
        dialog_formatSelect.setMinimumWidth(300)
        dialog_formatSelect.layout().addWidget(dropdown_formatSelect)
        dialog_formatSelect.layout().addWidget(button_OK)
        if dialog_formatSelect.exec():
            if dropdown_formatSelect.currentIndex() == 0:
                dialog = QtWidgets.QFileDialog(
                                self,
                                "Save tileset to image(s)",
                                "",
                                "(*.png)",
                                options=QtWidgets.QFileDialog.Option.DontUseNativeDialog,
                                )
                dialog.setFileMode(QtWidgets.QFileDialog.FileMode.Directory)
                dialog.setLabelText(QtWidgets.QFileDialog.DialogLabel.Accept, "Save")
                if dialog.exec():
                    path = dialog.selectedFiles()[0]
                    print(path+f"/{self.levelEdited_ovl_object.tilesetName.removesuffix(".bin")}_XXXX.png")
                    for i in range(self.tabs_level_tileset.count()):
                        tab = self.tabs_level_tileset.widget(i)
                        view: lib.widget.TilesetView = tab.children()[0]
                        print(tab.objectName())
                        qimage = QtGui.QImage(16*view.item_columns, 16*math.ceil(len(view.metaTiles)/view.item_columns), QtGui.QImage.Format.Format_ARGB32)
                        qimage.fill(QtCore.Qt.GlobalColor.transparent)
                        painter = QtGui.QPainter(qimage)
                        for metaTile_i, metaTile in enumerate(view.metaTiles):
                            painter.drawPixmap((metaTile_i%view.item_columns)*16,(metaTile_i//view.item_columns)*16, metaTile.pixmap())
                        painter.end()
                        qimage.save(path + f"/{self.levelEdited_ovl_object.tilesetName.removesuffix(".bin")}_{tab.objectName()}.png")
                    QtWidgets.QMessageBox.information(
                        self,
                        "Export Status",
                        "Export Complete!"
                    )
            elif dropdown_formatSelect.currentIndex() == 1:
                dialog = QtWidgets.QFileDialog(
                                self,
                                "Save Layout(s) to image",
                                "",
                                "(*.png)",
                                options=QtWidgets.QFileDialog.Option.DontUseNativeDialog,
                                )
                dialog.setFileMode(QtWidgets.QFileDialog.FileMode.Directory)
                dialog.setLabelText(QtWidgets.QFileDialog.DialogLabel.Accept, "Save")
                if dialog.exec():
                    path = dialog.selectedFiles()[0]
                    name = f"{self.levelEdited_ovl_object.tilesetName.removesuffix(".bin")}_{self.buttonGroup_view_focus.checkedButton().text().lower().replace(" ", "_")}.png"
                    print(path+"/"+name)
                    # Use layout0 as the reference, since it's the main layer, and the other layers are the same dimensions (in most cases?)
                    qimage = QtGui.QImage(256*self.levelEdited_ovl_object.screenLayout0.realWidth, 192*self.levelEdited_ovl_object.screenLayout0.height, QtGui.QImage.Format.Format_ARGB32)
                    qimage.fill(QtCore.Qt.GlobalColor.transparent)
                    painter = QtGui.QPainter(qimage)
                    depth_list = [None]*4 # Pre-fill the list with Nones to prevent index errors
                    for item in self.gfx_view_level.scene().items():
                        if not None in depth_list:
                            depth_list = sorted(depth_list) # layers must be drawn in order from furthest back to furthest in front, so ascending zValue
                            break
                        if isinstance(item, lib.widget.LevelTileItem) and not item.zValue() in depth_list:
                            depth_list[len(depth_list)-depth_list.count(None)] = item.zValue() # do the equivalent of append for a None-filled list
                    #print(depth_list)
                    for layer in range(4): # for each layer
                        for item in self.gfx_view_level.scene().items():
                            # if it's a visible tile
                            if isinstance(item, lib.widget.LevelTileItem) and self.group_view_hide.findChild(QtWidgets.QCheckBox, f"Layout {item.layout.id}").isChecked():
                                # and it's focused
                                if (self.buttonGroup_view_focus.checkedId() < 0 or item.layout.id == self.buttonGroup_view_focus.checkedId()):
                                    # and it's on the layer we are currently drawing
                                    if item.zValue() == depth_list[layer]:
                                        # screen_pos is a tuple with (row,column), so the y pos is first
                                        x = 256*item.screen_pos[1]+16*(item.index%16)
                                        y = 192*item.screen_pos[0]+16*(item.index//16)
                                        painter.setOpacity(item.opacity())
                                        painter.drawPixmap(x,y, item.pixmap())
                    painter.end()
                    qimage.save(path+"/"+name)
                    QtWidgets.QMessageBox.information(
                        self,
                        "Export Status",
                        "Export Complete!"
                    )

    def extract(self, data: bytes, name="", path="", format="", compress=["", ""]):
        """Returns whether or not the operation was successful"""
        ext = ""
        if name == "":
            print("Error, tried to extract nameless file!")
            return False
        if compress[0] == "decompression":
            try:
                if compress[1] == "LZ10":
                    data = ndspy.lz10.decompress(data)
                elif compress[1] == "BLZ":
                    data = ndspy.codeCompression.decompress(data)
            except TypeError as e:
                print(e)
                QtWidgets.QMessageBox.critical(
                self,
                "Decompression Failed",
                str(e)
                )
                print("Aborted file extraction.")
                return False

        print("file " + name + ": " + format)
        print(data[0x65:0xc5])

        # create a copy of the file outside ROM
        if format == "" or format == "Raw":
            ext = ".bin"
        else:
            if format == "English dialogue":
                ext = ".txt"
                try: # create multiple text files
                    text_list = lib.dialogue.DialogueFile(data).text_list
                    data = [""]*len(text_list)
                    for text_i, text in enumerate(text_list):
                        data[text_i] = bytes(text, "utf-8")
                except AssertionError: # not a real dialogue file
                    data = bytes(lib.dialogue.DialogueFile.binToText(data), "utf-8")
            elif format in ["Bitmap", "PNG", "JPG", "JPEG", "PPM", "XBM", "XPM"]:
                if format == "Bitmap":
                    ext = ".bmp"
                else:
                    ext = "." + format.lower()
                # round up to ensure data is not lost
                tiles = math.ceil(len(data)/(self.tile_width*self.tile_height))
                rows = math.ceil(tiles/self.tiles_per_row)
                palette = self.gfx_palette
                if len(self.gfx_palette) != len(set(self.gfx_palette)):
                    palette_choice = QtWidgets.QMessageBox.warning(
                        self,
                        "Lossy palette",
                        "The currently selected palette has duplicate colors, meaning information may be lost upon export.\nDo you want to use the default palette instead?",
                        buttons=QtWidgets.QMessageBox.StandardButton.Yes | QtWidgets.QMessageBox.StandardButton.No | QtWidgets.QMessageBox.StandardButton.Cancel
                    )
                    if palette_choice == QtWidgets.QMessageBox.StandardButton.Yes:
                        palette = self.GFX_PALETTES[0]
                    elif palette_choice == QtWidgets.QMessageBox.StandardButton.Cancel:
                        return False
                img = lib.datconv.binToQt(
                    data,
                    palette,
                    list(lib.datconv.CompressionAlgorithmEnum)[self.dropdown_gfx_depth.currentIndex()],
                    self.tiles_per_row,
                    rows,
                    self.tile_width,
                    self.tile_height
                )
                img.save(os.path.join(path + "/" + name.split(".")[0] + ext))
                print("image extracted!")
                return True
            elif format == "VX":
                ext = ".vx" # even if it is a folder, use extension to know what it contains when importing
                act = lib.act.ActImagine()
                load_vx_iter = act.load_vx(data)
                self.progressShow()
                for i, _ in enumerate(load_vx_iter):
                    self.progressUpdate(int(((i+1)/act.frames_qty)*100), f"Loading VX file (frame {i+1}/{act.frames_qty})", False)
                export_vx_iter = act.export_vxfolder(os.path.join(path + "/" + name + ext))
                for i, _ in enumerate(export_vx_iter):
                    self.progressUpdate(int(((i+1)/act.frames_qty)*100), f"Exporting VX folder (frame {i+1}/{act.frames_qty})")
                self.progressHide()
                return True
            else:
                print("could not find method for converting to specified format.")
                return False
        if compress[0] == " compression":
            if compress[1] == "LZ10":
                data = ndspy.lz10.compress(data)
            elif compress[1] == "BLZ":
                data = ndspy.codeCompression.compress(data)

        print(os.path.join(path + "/" + name.split(".")[0] + ext))
        if isinstance(data, (bytes, bytearray)): # one file
            with open(os.path.join(path + "/" + name.split(".")[0] + ext), 'wb') as f:
                f.write(data)
        else: # list of bytes
            for subdata_i, subdata in enumerate(data):
                with open(os.path.join(path + "/" + name.split(".")[0] + "_" + str(subdata_i) + ext), 'wb') as f:
                    f.write(subdata)
        print("File extracted!")
        return True

if __name__ == "__main__":
    app = QtWidgets.QApplication(sys.argv)
    w = MainWindow()
    if getattr(sys, 'frozen', False): # Running as a compiled .exe
        pyi_splash.update_text("Finalizing...")

    # Contents of widget sets, used in file_editor_show
    # Associates each mode with a set of widgets to show or hide
    class WidgetSets(enum.Enum):
            def __init__(self, id: enum.auto, widgets:list[QtWidgets.QWidget]):
                self.id = id
                self.widgets = widgets
            EMPTY = enum.auto(), [w.file_content_text]
            HEX = enum.auto(), [w.file_content_text, w.checkbox_textoverwite]
            # Associated with file display states
            DIALOGUE = enum.auto(), [
                w.file_content_text,
                w.checkbox_textoverwite,
                w.checkbox_preview,
                w.dropdown_textindex,
                w.gfx_view_dialogue
            ]
            GRAPHICS = enum.auto(), [
                w.file_content_gfx,
                w.checkbox_depthUpdate,
                w.label_depthUpdate,
                w.dropdown_gfx_depth,
                w.dropdown_gfx_index,
                w.dropdown_gfx_subindex,
                w.dropdown_gfx_palette,
                w.field_tile_width,
                w.field_tile_height,
                w.field_tiles_per_row,
                w.field_tiles_per_column,
                w.widget_colorpick,
                w.button_view_save,
                w.button_view_load
                ]
            OAM = enum.auto(), [
                w.file_content_oam,
                w.tabs_oam,
                w.dropdown_oam_entry
                ]
            PANM = enum.auto(), [
                w.dropdown_panm_entry,
                w.dropdown_panm_oamEntry,
                w.dropdown_panm_frame,
                w.field_panm_frameId,
                w.field_panm_frameDuration,
                w.checkbox_panm_loop,
                w.field_panm_loopStart,
                w.label_panm_colorSlots,
                w.field_panm_colorSlot0,
                w.field_panm_colorSlot1,
                w.widget_colorpick,
                w.gfx_view_panm
            ]
            FONT = enum.auto(), [
                w.file_content_gfx,
                w.field_tiles_per_row,
                w.field_tiles_per_column,
                w.field_font_charCount,
                w.field_font_width,
                w.field_font_height,
                w.label_font_indexingSpace,
                w.label_font_size,
                w.label_font_unusedStr,
                w.widget_colorpick
                ]
            # SOUND is not defined, so the set remains EMPTY and the "not supported" message can be seen
            #SOUND = enum.auto(), []
            VX = enum.auto(), [
                w.field_vxHeader_length,
                w.field_vxHeader_width,
                w.field_vxHeader_height,
                w.field_vxHeader_streamCount,
                w.field_vxHeader_framerate,
                w.field_vxHeader_sampleRate,
                w.field_vxHeader_quantizer,
                w.field_vxHeader_frameSizeMax,
                w.field_vxHeader_audioExtraDataOffset,
                w.field_vxHeader_seekTableOffset,
                w.field_vxHeader_seekTableEntryCount
                ]
            MODEL = enum.auto(), [
                w.dropdown_model_entry,
                w.dropdown_model_geometry,
                w.file_content_model
            ]
    w._post_init() # finalize now that WidgetSets exists

    def handle_exception(exc_type, exc_value: BaseException, exc_tb):
        result = QtWidgets.QMessageBox.critical(
            None,
            exc_type.__name__,
            str(exc_value),
            QtWidgets.QMessageBox.StandardButton.Ignore, QtWidgets.QMessageBox.StandardButton.Abort)
        if result == QtWidgets.QMessageBox.StandardButton.Abort:
            app.quit()
        
        sys.__excepthook__(exc_type, exc_value, exc_tb)
    sys.excepthook = handle_exception
    #run the app
    app.exec()
    # After execution
    w.firstLaunch = False
    lib.ini_rw.write(w)
    if os.path.exists(w.temp_path) and w.romToEdit_name != "":
        try:
            os.remove(w.temp_path) # delete temporary ROM
        except OSError as error:
            print(error)