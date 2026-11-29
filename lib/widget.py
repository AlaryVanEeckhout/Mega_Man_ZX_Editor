from PyQt6 import QtGui, QtWidgets, QtCore
import lib
from .common import PATH_ROOT

class Toolbar(QtWidgets.QToolBar):
    def __init__(self, *args, span: list[int]=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.SPAN = span
        if self.SPAN != None:
            self.setMinimumSize(self.SPAN[0], self.SPAN[0])
            self.orientationChanged.connect(lambda: self.setMaximumSize(
                self.SPAN[1] if self.orientation() == QtCore.Qt.Orientation.Horizontal else self.SPAN[0],
                self.SPAN[0] if self.orientation() == QtCore.Qt.Orientation.Horizontal else self.SPAN[1]))

class PixmapItem(QtWidgets.QGraphicsPixmapItem):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._interactible = True
        self._shapeIncludesTransparency = True
        # fix unwanted gaps between items when scaling, at the cost of performance
        self.setCacheMode(QtWidgets.QGraphicsPixmapItem.CacheMode.ItemCoordinateCache)

    def shape(self):
        if self._interactible:
                # Normal selection behavior using the base class shape
            if self._shapeIncludesTransparency:
                path = QtGui.QPainterPath()
                path.addRect(self.boundingRect())
                return path
            else:
                return super().shape()
        # itemAt() passes right through to items underneath
        return QtGui.QPainterPath()

    def getWindow(self):
        if self.scene():
            return self.scene().parent().window()

    def setInteractible(self, enabled: bool):
        self._interactible = enabled
    
    def setTrueShape(self, enabled: bool):
        self._shapeIncludesTransparency = not enabled

class TilesetItem(PixmapItem):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.setFlags(QtWidgets.QGraphicsPixmapItem.GraphicsItemFlag.ItemIsSelectable)
        self.pixmaps = [] # depending on tileset offset
        self._selection_pens = [
            QtGui.QPen(0x000000, 2, QtCore.Qt.PenStyle.SolidLine, join=QtCore.Qt.PenJoinStyle.MiterJoin),
            QtGui.QPen(0xffffff, 2, QtCore.Qt.PenStyle.DotLine, join=QtCore.Qt.PenJoinStyle.MiterJoin)
        ]
        self._selection_rects = [None]*len(self._selection_pens)
        self.selectionPaint_update()
        

    def selectionPaint_update(self):
        for pen_i, pen in enumerate(self._selection_pens):
            self._selection_rects[pen_i] = self.boundingRect().toRect().adjusted(
                1+pen.width()//2, 
                1+pen.width()//2, 
                -pen.width()//2, 
                -pen.width()//2
            )
        

    def paint(self, painter, option, widget):
        is_selected = option.state & QtWidgets.QStyle.StateFlag.State_Selected
        option.state &= ~QtWidgets.QStyle.StateFlag.State_Selected # mask out the default selection box
    
        super().paint(painter, option, widget)
    
        # Custom selection color border
        if is_selected:
            painter.save() # back up old configuration
            painter.setRenderHints(painter.RenderHint.Antialiasing, False)

            for i in range(len(self._selection_pens)):
                painter.setPen(self._selection_pens[i])
                painter.drawRect(self._selection_rects[i])
            painter.restore() # return to expected configuration

class LevelTileItem(PixmapItem):
    def __init__(self, *args, index: int=0, id: int=0, screen_pos: tuple[int]=(0,0), layout: lib.level.ScreenLayout, offset_name: str=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.index = index
        self.id = id
        self.screen_pos = screen_pos
        self.layout = layout
        self.offset_name = offset_name
        self.tileGroup: list[LevelTileItem] = None
        self.updateToolTip()

    def updateToolTip(self):
        self.setToolTip(f"Layout {self.layout.id}\nScreen (row {self.screen_pos[0]}, col {self.screen_pos[1]}): \nID 0x{self.screen_id:02X}")

    @property
    def screen_id(self):
        return self.layout.layout[self.screen_pos[0]][self.screen_pos[1]]

    def tileReplace(self, item: QtWidgets.QGraphicsPixmapItem):
        if item == None: return
        #print(f"tile {self.index} of screen {self.screen} = {self.getWindow().gfx_view_tileset.metaTiles.index(item)}")
        self.setPixmap(item.pixmap())
        view: lib.widget.TilesetView = self.getWindow().tabs_level_tileset.currentWidget().children()[0]
        self.id = view.metaTiles.index(item)

class LevelEntityItem(QtWidgets.QGraphicsItemGroup):
    def __init__(self, *args, parentView: LevelView=None, coordIndex:int=0, coord:dict[str]={}, slot:dict[str]={}, slotnames:dict[str]={}, displayBase:int=10, alphanumeric=False, graphicItems:list[PixmapItem]=[], **kwargs):
        super().__init__(*args, **kwargs)
        self.parentView = parentView
        self.coordIndex = coordIndex # Entities are ordered from top to bottom, left to right
        self.displayBase = displayBase
        self.alphanumeric = alphanumeric
        #self._coord = coord
        #self._slot = slot
        #self._slotnames = slotnames
        x = self.parentView.getSceneX(coord["x"])
        y = self.parentView.getSceneY(coord["y"])
        self.setPos(x, y)
        self._item_rect = QtWidgets.QGraphicsRectItem(-8, -8, 16, 16, self)
        self._item_rect.setZValue(1)
        self._item_rect.setPen(0x0010A0)
        self._item_text = QtWidgets.QGraphicsSimpleTextItem(lib.datconv.numToStr(coord["slot"], self.displayBase, self.alphanumeric), self)
        self._item_text.setZValue(1)
        self._item_text.setPen(QtGui.QPen(0x220000, 0.5))
        self._item_text.setTransformOriginPoint(self._item_text.boundingRect().center())
        self._item_text.setScale(1.25)
        for item in graphicItems:
            item.setParentItem(self)
        self.addToGroup(self._item_rect) # only the rect (and children) is selectable
        self.setFlags(QtWidgets.QGraphicsItem.GraphicsItemFlag.ItemIsSelectable |
                      QtWidgets.QGraphicsItem.GraphicsItemFlag.ItemIsMovable |
                      QtWidgets.QGraphicsItem.GraphicsItemFlag.ItemSendsGeometryChanges)
        self.updateInfo(coord=coord, slotnames=slotnames)
        
    def updateInfo(self, coord:dict[str], slotnames:dict[str]):
        self._item_text.setBrush(0x80FF80 if not slotnames["subkind"].startswith("0x") else 0xFF90E0)
        self._item_text.setText(lib.datconv.numToStr(coord["slot"], self.displayBase, self.alphanumeric))
        self._item_text.setPos(-self._item_text.boundingRect().center())
        self.setToolTip(f"""Entity {lib.datconv.numToStr(self.coordIndex, self.displayBase, self.alphanumeric)}\
                                \nX: {lib.datconv.numToStr(coord["x"], self.displayBase, self.alphanumeric)}\
                                \nY: {lib.datconv.numToStr(coord["y"], self.displayBase, self.alphanumeric)}\
                                \nSlot: {lib.datconv.numToStr(coord["slot"], self.displayBase, self.alphanumeric)}\
                                \nFlags: {slotnames["flag"]}\
                                \nKind: {slotnames["kind"]}\
                                \nSub-Kind: {slotnames["subkind"]}\
                                \nRole: {slotnames["role"]}\
                                \nModifier: {slotnames["modifier"]}\
                                \nunk5: {slotnames["unk5"]}\
                                \nunk6: {slotnames["unk6"]}\
                                \nunk7: {slotnames["unk7"]}\
                                \nunk8: {slotnames["unk8"]}\
                                \nunk9: {slotnames["unk9"]}\
                                \nunkA: {slotnames["unkA"]}\
                                \nunkB: {slotnames["unkB"]}""")
        
    def itemChange(self, change: QtWidgets.QGraphicsPixmapItem.GraphicsItemChange, value: QtCore.QVariant):
        if change == QtWidgets.QGraphicsPixmapItem.GraphicsItemChange.ItemPositionChange and self.scene() and self.isUnderMouse():
            if QtWidgets.QApplication.mouseButtons() == QtCore.Qt.MouseButton.LeftButton:
                cursor_pos = self.scene().parent().mapToScene(self.scene().parent().mapFromGlobal(self.cursor().pos().toPointF()).toPoint())
                #print(value, cursor_pos)
                x = min(max(0, self.parentView.getTrueX(cursor_pos.x())), 0xFFFFFFFF)
                y = min(max(0, self.parentView.getTrueY(cursor_pos.y())), 0xFFFF)
                self.getWindow().field_level_entities_coords_x.setValue(x)
                self.getWindow().field_level_entities_coords_y.setValue(y)
                return QtCore.QPointF(self.parentView.getSceneX(x), self.parentView.getSceneY(y))
            else:
                return value
        else:
            return super().itemChange(change, value)
    
    def getWindow(self):
        if self.parentView is not None:
            return self.parentView.window()
        elif self.scene():
            return self.scene().parent().window()

class OAMObjectItem(PixmapItem):
    def __init__(self, *args, id=0, editable=False, **kwargs):
        super().__init__(*args, **kwargs)
        self._shapeIncludesTransparency = False
        self.obj_id = id
        self.editable = editable
        if editable:
            self.setFlags(QtWidgets.QGraphicsPixmapItem.GraphicsItemFlag.ItemIsSelectable |
                        QtWidgets.QGraphicsPixmapItem.GraphicsItemFlag.ItemIsMovable |
                        QtWidgets.QGraphicsPixmapItem.GraphicsItemFlag.ItemSendsGeometryChanges)

    def itemChange(self, change: QtWidgets.QGraphicsPixmapItem.GraphicsItemChange, value: QtCore.QVariant):
        if change == QtWidgets.QGraphicsPixmapItem.GraphicsItemChange.ItemPositionChange and self.scene():
            if QtWidgets.QApplication.mouseButtons() == QtCore.Qt.MouseButton.LeftButton:
                view_parent: OAMView = self.getWindow().file_content_oam
                if view_parent.boundaries is not None:
                    rect = view_parent.boundaries.rect()
                    x = min(max(rect.left(), value.x()), rect.right())
                    y = min(max(rect.top(), value.y()), rect.bottom())
                    return QtCore.QPointF(int(x), int(y))
                else: 
                    return value
            else:
                return value
        else:
            return super().itemChange(change, value)
    
    def setSelected(self, selected):
        if selected:
            self.scene().views()[0].item_current = self
        super().setSelected(selected)
    
    def mousePressEvent(self, event):
        super().mousePressEvent(event)
        if self.editable:
            self.getWindow().dropdown_oam_obj.setCurrentIndex(self.obj_id)
            self.getWindow().treeCall()

    def mouseMoveEvent(self, event):
        super().mouseMoveEvent(event)
        if self.editable:
            # prevent drag from emitting valueChanged signal, because it affects item position in turn
            self.getWindow().field_objX.blockSignals(True)
            self.getWindow().field_objY.blockSignals(True)
            self.getWindow().field_objX.setValue(self.scenePos().x())
            self.getWindow().field_objY.setValue(self.scenePos().y())
            self.getWindow().field_objX.blockSignals(False)
            self.getWindow().field_objY.blockSignals(False)
            self.getWindow().button_file_save.setEnabled(True)

class View(QtWidgets.QGraphicsView):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.SCALE_MIN = 0.075
        self.SCALE_MAX = 50
        self.SCALE_FACTOR = 1.25
        #Antialiasing:
        # OAMView = prevent weird scaling artifacts on overlapping items
        # LevelView = Fix details disappearing at certain zoom levels
        self.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing, True)
        self.setOptimizationFlags(QtWidgets.QGraphicsView.OptimizationFlag.DontAdjustForAntialiasing |
                                  QtWidgets.QGraphicsView.OptimizationFlag.DontSavePainterState)
        self.setTransformationAnchor(QtWidgets.QGraphicsView.ViewportAnchor.AnchorUnderMouse)
        self.setScene(QtWidgets.QGraphicsScene())
        self.scene().setParent(self) # allow to find MainWindow from scene
        self.setMouseTracking(True)
        self.mousePressed = False
        self.mouseLeftPressed = False
        self.mouseRightPressed = False

    def getMainWindow(self):
        if hasattr(self.window(), "rom"):
            return self.window()
        else:
            return self.window().parent()

    def fitInView2(self, scale=True):
        self.setSceneRect(self.scene().itemsBoundingRect())
        self.fitInView(self.sceneRect(), QtCore.Qt.AspectRatioMode.KeepAspectRatio if scale else QtCore.Qt.AspectRatioMode.KeepAspectRatioByExpanding)
    
    def mouseMoveEvent(self, event):
        self.viewport().update() # prevent leftover graphics from previous render frame
        return super().mouseMoveEvent(event)
    
    def mousePressEvent(self, event):
        #print("QGraphicsView mousePress")
        self.mousePressed = True
        self.mouseLeftPressed = (event.button() == QtCore.Qt.MouseButton.LeftButton)
        self.mouseRightPressed = (event.button() == QtCore.Qt.MouseButton.RightButton)
        self.viewport().update()
        return super().mousePressEvent(event)
    
    def mouseReleaseEvent(self, event):
        #print("QGraphicsView mouseRelease")
        if self.mousePressed:
            self.mousePressed = False
            self.mouseLeftPressed = False
            self.mouseRightPressed = False
        super().mouseReleaseEvent(event)
    
    def wheelEvent(self, event):
        if event.modifiers() == QtCore.Qt.KeyboardModifier.ControlModifier:
            if event.angleDelta().y() > 0:
                factor = self.SCALE_FACTOR
                if self.transform().m11() >= self.SCALE_MAX:
                    factor = 1
            else:
                factor = 1/self.SCALE_FACTOR
                if self.transform().m11() <= self.SCALE_MIN:
                    factor = 1
            trans = QtGui.QTransform(self.transform().m11()*factor,0,0,0,self.transform().m22()*factor,0, 0, 0, 1)
            self.setTransform(trans)

        elif event.modifiers() == QtCore.Qt.KeyboardModifier.ShiftModifier:
            self.horizontalScrollBar().setSliderPosition(self.horizontalScrollBar().sliderPosition()-event.angleDelta().y())
        else:
            self.verticalScrollBar().setSliderPosition(self.verticalScrollBar().sliderPosition()-event.angleDelta().y())


class GFXView(View):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.horizontalScrollBar().setCursor(QtCore.Qt.CursorShape.ArrowCursor)
        self.verticalScrollBar().setCursor(QtCore.Qt.CursorShape.ArrowCursor)
        self._graphic = QtWidgets.QGraphicsPixmapItem()
        self.scene().addItem(self._graphic)
        self.pen = QtGui.QPen()
        self.pen.setColor(0x00010101) # grayscale color for indexed images
        self.start = QtCore.QPoint()
        self.end = QtCore.QPoint()
        self.end_previous = QtCore.QPoint()
        self.mousePressed = False
        self.draw_mode = "pixel"
        self.rectangle = None # used for drawing rectangles

    def resetScene(self):
        self.scene().clear()
        self.rectangle = None
        self._graphic = QtWidgets.QGraphicsPixmapItem()
        self.scene().addItem(self._graphic)

    #def setGraphic(self, pixmap: QtGui.QPixmap=None):
    #    if pixmap and not pixmap.isNull():
    #        self._empty = False
    #        self._graphic.setPixmap(pixmap)
    #    else:
    #        self._empty = True
    #        self._graphic.setPixmap(QtGui.QPixmap())
    #        #self._graphic.pixmap()
    #    self.fitInView()


    def drawShape(self):
        if self.draw_mode == "pixel":
            gfx_zone = self._graphic.pixmap() # create a pixmap that can be used by painter
            painter = QtGui.QPainter()
            painter.begin(gfx_zone) # image is auto-converted to Format_Grayscale8 for painting thanks to the NoFormatConversion flag which kept it in Format_Indexed8 until then
            painter.setPen(self.pen)

            pos = QtCore.QLine(int(self.end_previous.x()),int(self.end_previous.y()),int(self.end.x()),int(self.end.y()))
            painter.drawLine(pos)

            painter.end() # release resources to prevent crash
            # unfortunately, toImage does not return a QImage in indexed format, so the format must be corrected manually
            img = gfx_zone.toImage().convertToFormat(QtGui.QImage.Format.Format_Grayscale8).convertToFormat(QtGui.QImage.Format.Format_Indexed8) # convert from grayscale to indexed
            img.setColorTable(self.getMainWindow().gfx_palette) # re-apply colors
            self._graphic.setPixmap(QtGui.QPixmap.fromImage(img, QtCore.Qt.ImageConversionFlag.NoFormatConversion))
            self.getMainWindow().button_file_save.setDisabled(False)
        elif self.draw_mode == "rectangle":
            width = abs(self.start.x() - self.end.x())
            height = abs(self.start.y() - self.end.y())
            if self.rectangle == None:
                self.rectangle = self.scene().addRect(min(self.start.x(), self.end.x()), min(self.start.y(), self.end.y()), width, height, self.pen)
            else:
                self.rectangle.setRect(min(self.start.x(), self.end.x()), min(self.start.y(), self.end.y()), width, height)
                self.rectangle.setPen(self.pen)

    def createGrid(self, tileWidth: int=8, tileHeight: int=8):
        # cleanup previous grid if applicable
        for line in self.scene().items():
            if isinstance(line, QtWidgets.QGraphicsLineItem):
                self.scene().removeItem(line)
        if self._graphic.pixmap().isNull(): return
        img = self._graphic.pixmap().toImage().scaled(1, 1, transformMode=QtCore.Qt.TransformationMode.SmoothTransformation) # get average
        img.invertPixels() # for a contrasting grid color
        #print(color.getRgb())
        pen = QtGui.QPen(img.pixelColor(0, 0))
        pen.setWidthF(0.05) # extra thin line
        pos = [self._graphic.scenePos().x(), self._graphic.scenePos().y()]
        size = [self._graphic.pixmap().size().width(), self._graphic.pixmap().size().height()]
        if tileWidth != 0:
            for i in range(1, size[0]//tileWidth):
                vline = QtCore.QLineF(pos[0]+i*tileWidth, pos[1], pos[0]+i*tileWidth, pos[1]+size[1])
                self.scene().addLine(vline, pen)
        
        if tileHeight != 0:
            for i in range(1, size[1]//tileHeight):
                hline = QtCore.QLineF(pos[0], pos[1]+i*tileHeight, pos[0]+size[0], pos[1]+i*tileHeight)
                self.scene().addLine(hline, pen)

    def mousePressEvent(self, event):
        #print("QGraphicsView mousePress")
        self.mousePressed = True
        # Reset vars to avoid abnormal drawing positions
        self.start = self.mapToScene(event.pos())
        self.end = self.start
        self.end_previous = self.end
        if event.button() == QtCore.Qt.MouseButton.LeftButton:
            self.draw_mode = "pixel"
        elif event.button() == QtCore.Qt.MouseButton.RightButton:
            self.draw_mode = "rectangle"
        self.drawShape()

    def mouseMoveEvent(self, event):
        super().mouseMoveEvent(event) # allow Anchor under mouse
        #print("QGraphicsView mouseMove")
        self.end = self.mapToScene(event.pos())
        if self._graphic.isUnderMouse():
            self.setCursor(QtGui.QCursor(QtCore.Qt.CursorShape.CrossCursor))
        else:
            self.setCursor(QtGui.QCursor(QtCore.Qt.CursorShape.ArrowCursor))
        if self.mousePressed:
            self.drawShape()
        if self.draw_mode != "rectangle":
            self.end_previous = self.end

    def mouseReleaseEvent(self, event):
        #print("QGraphicsView mouseRelease")
        self.mousePressed = False

class OAMView(View):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.boundaries: QtWidgets.QGraphicsRectItem = None
        self.item_current: OAMObjectItem | None = None

    def addItem(self, item: OAMObjectItem):
        if self.window().checkbox_noOAMItemCache.isChecked():
            item.setCacheMode(QtWidgets.QGraphicsPixmapItem.CacheMode.NoCache)
        self.scene().addItem(item)

class TilesetView(View):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.item_spacing = 1
        self.item_columns = 16
        self.metaTiles: list[LevelTileItem] = []
        self.item_first = None # first selected item
        self.scene().selectionChanged.connect(self.selectionChange)
        self.shortcut_left = QtGui.QShortcut(QtGui.QKeySequence("left"), self, lambda: self.moveSelection(-1), context=QtCore.Qt.ShortcutContext.WidgetShortcut)
        self.shortcut_right = QtGui.QShortcut(QtGui.QKeySequence("right"), self, lambda: self.moveSelection(1), context=QtCore.Qt.ShortcutContext.WidgetShortcut)
        self.shortcut_up = QtGui.QShortcut(QtGui.QKeySequence("up"), self, lambda: self.moveSelection(-self.item_columns), context=QtCore.Qt.ShortcutContext.WidgetShortcut)
        self.shortcut_down = QtGui.QShortcut(QtGui.QKeySequence("down"), self, lambda: self.moveSelection(self.item_columns), context=QtCore.Qt.ShortcutContext.WidgetShortcut)

    def moveSelection(self, direction:int):
        if len(self.scene().selectedItems()) >= 1:
            self.item_first.setSelected(False)
            self.item_first = self.metaTiles[min(max(0, self.metaTiles.index(self.item_first)+direction), len(self.metaTiles)-1)]
            if self.item_first != None:
                self.item_first.setSelected(True)

    def mousePressEvent(self, event: QtGui.QMouseEvent):
        item_dest = self.itemAt(event.pos())
        if event.modifiers() == QtCore.Qt.KeyboardModifier.ShiftModifier and not None in [self.item_first, item_dest]:
            #print(self.item_first.pos(), item_dest.pos())
            select_rect = QtCore.QRectF(self.item_first.pos(), item_dest.pos())
            select_rect.setHeight(1 if select_rect.height() == 0 else select_rect.height())
            select_rect.setWidth(1 if select_rect.width() == 0 else select_rect.width())
            items = [item for item in self.scene().items() if item.sceneBoundingRect().intersects(select_rect)]
            for item in items:
                item.setSelected(True)
        else:
            super().mousePressEvent(event)
        self.viewport().update()
    
    def selectionChange(self):
        #print(self.scene().selectedItems())
        if len(self.scene().selectedItems()) == 1:
            self.item_first = self.scene().selectedItems()[0]

class LevelView(View):
    def __init__(self, *args,  screenSpacing: int=0, **kwargs):
        super().__init__(*args, **kwargs)
        self.tileGroups: list[list[list[LevelTileItem]]] = []
        self.screenSpacing = screenSpacing

    def drawForeground(self, painter, rect):
        if self.getMainWindow().tabs_level_tileset.currentWidget() is not None:
            view: lib.widget.TilesetView = self.getMainWindow().tabs_level_tileset.currentWidget().children()[0]
            if len(view.scene().selectedItems()) > 0:
                min_x = float('inf')
                min_y = float('inf')
                max_x = float('-inf')
                max_y = float('-inf')
                for item in view.scene().selectedItems():
                    pos = item.scenePos() 
                    if pos.x() < min_x: min_x = pos.x()
                    if pos.y() < min_y: min_y = pos.y()
                    if pos.x() > max_x: max_x = pos.x()
                    if pos.y() > max_y: max_y = pos.y()
                true_width = ((max_x - min_x)//(16+view.item_spacing) + 1)*16
                true_height = ((max_y - min_y)//(16+view.item_spacing) + 1)*16
                scene_pos = self.mapToScene(self.mapFromGlobal(self.cursor().pos()))

                x = ((self.getTrueX(scene_pos.x()-0.25)//16)*16)
                y = ((self.getTrueY(scene_pos.y()-0.25)//16)*16)
                delta_x = ((min_x - view.item_first.x())//(16+view.item_spacing)) * 16 # get offset of first item from selection origin
                delta_y = ((min_y - view.item_first.y())//(16+view.item_spacing)) * 16
                final_width = self.getSceneX(x+delta_x+true_width-1)-self.getSceneX(x+delta_x)+1 # -1 and +1 to prevent extending size by screenSpacing on edge
                final_height = self.getSceneY(y+delta_y+true_height-1)-self.getSceneY(y+delta_y)+1

                painter.save()
                painter.setPen(QtGui.QPen(QtGui.QColor.fromRgba(0xA0FF0000), 2))
                painter.setBrush(QtGui.QColor.fromRgba(0x60FF0000))
                painter.drawRect(QtCore.QRectF(self.getSceneX(x+delta_x), self.getSceneY(y+delta_y), final_width, final_height))
                painter.restore()
        return super().drawForeground(painter, rect)

    def getSceneX(self, x:int):
        """Convert X pos to scene X pos, which takes spacing into account"""
        return int(x+self.screenSpacing*(x//lib.level.SCREEN_WIDTH))
    
    def getTrueX(self, x:int):
        """Convert scene X pos to normal X pos"""
        return int(x-self.screenSpacing*(x//lib.level.SCREEN_WIDTH))
    
    def getSceneY(self, y:int):
        """Convert Y pos to scene Y pos, which takes spacing into account"""
        return int(y+self.screenSpacing*(y//lib.level.SCREEN_HEIGHT))

    def getTrueY(self, y:int):
        """Convert scene Y pos to normal Y pos"""
        return int(y-self.screenSpacing*(y//lib.level.SCREEN_HEIGHT))
    
    def addItem(self, item: LevelTileItem):
        if self.window().checkbox_noLevelItemCache.isChecked():
            item.setCacheMode(QtWidgets.QGraphicsPixmapItem.CacheMode.NoCache)
        self.scene().addItem(item)

    def scrollContentsBy(self, dx, dy):
        self.viewport().update()
        return super().scrollContentsBy(dx, dy)

    def mousePressEvent(self, event):
        super().mousePressEvent(event)
        self.levelInteract(event)

    def mouseMoveEvent(self, event):
        super().mouseMoveEvent(event)
        self.levelInteract(event)

    def levelInteract(self, event: QtGui.QMouseEvent):
        if not self.mousePressed: return
        if self.getMainWindow().tabs_level_tileset.currentWidget() is None: return
        view: lib.widget.TilesetView = self.getMainWindow().tabs_level_tileset.currentWidget().children()[0]
        if len(view.scene().selectedItems()) > 0:
            if self.mouseLeftPressed:
                self.tileDraw(event.pos())
            elif self.mouseRightPressed:
                self.tilePick(event.pos(), event.modifiers() in [QtCore.Qt.KeyboardModifier.ShiftModifier, QtCore.Qt.KeyboardModifier.ControlModifier])
        else:
            item_target = self.itemAt(event.pos())
            if isinstance(item_target, LevelTileItem):
                if event.button() == QtCore.Qt.MouseButton.LeftButton:
                    # select screen to swap position?
                    print("screen swap")
                elif event.button() == QtCore.Qt.MouseButton.RightButton:
                    # bring up contextual menu to modify screen in room layout
                    #print(f"layout{item_target.layout.id}, screen ID: 0x{item_target.screen_id:02X}")
                    self.getMainWindow().tabs_level.setCurrentWidget(self.getMainWindow().page_level_screens)
                    self.getMainWindow().tabs_level_screens.setCurrentIndex(item_target.layout.id)
                    scroll_area: QtWidgets.QScrollArea = self.getMainWindow().tabs_level_screens.currentWidget()
                    target_sb: BetterSpinBox = scroll_area.widget().findChild(BetterSpinBox, f"{item_target.screen_pos}")
                    for widget in scroll_area.widget().findChildren(BetterSpinBox):
                        if widget == target_sb: # target_sb is therefore not None
                            target_sb.selectAll()
                            scroll_area.ensureVisible(target_sb.pos().x(), target_sb.pos().y())
                        else:
                            widget.lineEdit().deselect()
                        

    def tileDraw(self, pos: QtCore.QPoint):
        view: lib.widget.TilesetView = self.getMainWindow().tabs_level_tileset.currentWidget().children()[0]
        sItem_event = view.item_first
        for sItem in view.scene().selectedItems():
            sItem_delta = sItem.pos().toPoint()-sItem_event.pos().toPoint()
            sItem_delta_spacing = QtCore.QPoint(sItem_delta.x()//16, sItem_delta.y()//16)
            sItem_delta_transformed = (sItem_delta-sItem_delta_spacing)*self.getMainWindow().gfx_view_level.transform().m11()
            item_target = self.itemAt(pos+sItem_delta_transformed)
            active_layer = self.getMainWindow().buttonGroup_view_focus.checkedId()
            if isinstance(item_target, LevelTileItem) and (active_layer < 0 or item_target.layout.id == active_layer):
                for item in item_target.tileGroup:
                    if item != sItem:
                        item.tileReplace(sItem)
                        self.getMainWindow().button_level_save.setEnabled(True)
                self.getMainWindow().levelEdited_object.levels[self.getMainWindow().dropdown_level_type.currentIndex()].screens[item_target.screen_id][item_target.index] = item_target.id
        
    def tilePick(self, pos: QtCore.QPoint, keepSelection=False):
        item_target = self.itemAt(pos)
        if not isinstance(item_target, LevelTileItem): return
        view: lib.widget.TilesetView = self.getMainWindow().tabs_level_tileset.findChild(QtWidgets.QWidget, item_target.offset_name).children()[0]
        self.getMainWindow().tabs_level_tileset.setCurrentWidget(view.parent()) # move to the appropriate tileset for this screen
        if not keepSelection:
            for item in view.scene().selectedItems():
                item.setSelected(False)
        view.metaTiles[item_target.id].setSelected(True)
        view.centerOn(view.metaTiles[item_target.id]) # ensure the selected tile is visible

class GridLayout(QtWidgets.QGridLayout):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._columns = 0 # amount of used columns
        self._rows = 0
    
    def addWidget(self, *args, **kwargs):
        super().addWidget(*args, **kwargs)
        item_pos = self.getItemPosition(self.indexOf(args[0]))
        self._rows = max(self._rows, item_pos[0]+1)
        self._columns = max(self._columns, item_pos[1]+1)
    
    def addItem2(self, *args, **kwargs):
        super().addItem(*args, **kwargs)
        item_pos = self.getItemPosition(self.indexOf(args[0]))
        self._rows = max(self._rows, item_pos[0]+1)
        self._columns = max(self._columns, item_pos[1]+1)
    
    def addLayout(self, *args, **kwargs):
        super().addLayout(*args, **kwargs)
        item_pos = self.getItemPosition(self.indexOf(args[0]))
        self._rows = max(self._rows, item_pos[0]+1)
        self._columns = max(self._columns, item_pos[1]+1)

    def rearrange(self, columns: int, rows: int=-1):
        if columns == self._columns and self._rows == rows: return
        column_index = 0
        row_index = 0
        column_target = 0
        row_target = 0
        #print(self._rows, rows)
        #print(self._columns, columns)
        for item_index in range(self.count()):
            column_index = item_index%self._columns
            row_index = item_index//self._columns
            column_target = item_index%columns
            row_target = item_index//columns
            #print(row_index)
            item = self.itemAtPosition(row_index, column_index)
            item_target = self.itemAtPosition(row_target, column_target)
            #print(item.widget().pos()-self.contentsRect().topLeft())
            if rows != -1 and row_target >= rows:
                item.widget().hide()
            else:
                item.widget().show()
            if item_target == item:
                continue
            else:
                self.removeItem(item)
                self.addItem(item, row_target, column_target)
        self._columns = columns
        self._rows = row_target+1 if rows == -1 else rows

class EditorTree(QtWidgets.QTreeWidget):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.header().setMinimumSectionSize(2)
        self.ContextNameType = "[Filenames]"

    def getMainWindow(self):
        if hasattr(self.window(), "rom"):
            return self.window()
        else:
            return self.window().parent()

    def contextMenuOpen(self): #quick menu to export or replace selected file
        self.context_menu = QtWidgets.QMenu(self)
        self.context_menu.setGeometry(self.cursor().pos().x(), self.cursor().pos().y(), 50, 50)
        contextName = self.ContextNameType + self.currentItem().text(0)
        if self.ContextNameType == "[Filenames]":
            contextName = self.currentItem().text(1) + ("." + self.currentItem().text(2)).replace(".Folder", " and contents")
        exportAction = self.context_menu.addAction("Export " + contextName)
        importAction = self.context_menu.addAction("Replace " + contextName)
        deleteAction = self.context_menu.addAction("Delete " + contextName)
        if self.currentItem().text(2) == "sdat":
            sdatAction = self.context_menu.addAction("Open Sound Archive")
        action2 = self.context_menu.exec()
        if action2 is not None:
            if action2 == exportAction:
                self.getMainWindow().exportCall(self.currentItem())
            elif action2 == importAction:
                self.getMainWindow().replaceCall(self.currentItem())
            elif action2 == deleteAction:
                self.getMainWindow().deleteCall(self.currentItem())
            elif action2 == sdatAction:
                self.getMainWindow().dialogOpenCall("dialog_sdat")
                self.getMainWindow().dropdown_sdat.setCurrentIndex(self.getMainWindow().dropdown_sdat.findText(self.currentItem().text(0), QtCore.Qt.MatchFlag.MatchContains))
    
    def mousePressEvent(self, event: QtCore.QEvent): #redefine mouse press to insert custom code on right click
        if event.type() == QtCore.QEvent.Type.MouseButtonPress:
            super(EditorTree, self).mousePressEvent(event)
            if event.button() == QtCore.Qt.MouseButton.RightButton and self.currentItem() != None: # execute different code if right click
                self.contextMenuOpen()

class HoldButton(QtWidgets.QPushButton): #change class to use pyqt signals instead
    pressed_quick = QtCore.pyqtSignal(bool)
    held = QtCore.pyqtSignal(bool)
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.counter = 0
        self.rate = 100
        self.allow_press = False
        self.allow_repeat = True
        self.press_quick_threshold = 1
        self.timer = QtCore.QTimer(self)
        self.timer.timeout.connect(self.on_timeout)
        self.pressed.connect(self.on_press)
        self.released.connect(self.on_release)
        #self.timeout_func = None # when button held

    def on_timeout(self):
        #print(str(self.counter) + " vs " + str(self.press_quick_threshold))
        self.counter += 1
        if self.counter > self.press_quick_threshold:
            #print("hold " + str(self.counter))
            self.held.emit(True)
            if not self.allow_repeat:
                self.counter = -1
                self.timer.stop()
                self.setDown(False)

    def on_press(self):
        #print("pressed")
        self.counter = 0
        self.timer.start(self.rate)

    def on_release(self):
        #print("release " + str(self.counter))
        self.timer.stop()
        #self.held.emit(False)
        if self.counter != -1 and self.counter <= self.press_quick_threshold and self.allow_press == True:
            self.pressed_quick.emit(True)
            #print("quick")
        #self.pressed_quick.emit(False)
        self.counter = -1

class PlayButton(QtWidgets.QPushButton):
    frameRequested = QtCore.pyqtSignal(bool)
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.rate = int(1000/60) #  1 step at 60 fps
        self.counter = 0
        self.timer = QtCore.QTimer(self)
        self.timer.timeout.connect(self.on_timeout)
        self.pressed.connect(self.on_press)
        self.icon_play = QtGui.QIcon(PATH_ROOT + 'icons/control.png')
        self.icon_pause = QtGui.QIcon(PATH_ROOT + 'icons/control-pause.png')
        self.setIcon(self.icon_play)

    def on_timeout(self):
        self.counter += 1
        self.frameRequested.emit(True)

    def on_press(self):
        if self.timer.isActive():
            self.timer.stop()
            self.setIcon(self.icon_play)
        else:
            self.timer.start(self.rate)
            self.setIcon(self.icon_pause)
    
    def autoPause(self):
        self.timer.stop()
        self.counter = 0
        self.setIcon(self.icon_play)
    
class BetterSpinBox(QtWidgets.QDoubleSpinBox): # todo: fix valueChanged emiting value as a float
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.dynamic_base = True
        self.alphanum = True
        self.numbase = 10
        self.setKeyboardTracking(False) # I don't even know why this isn't false by default
        self.setRange(-0xFFFFFFFF, 0xFFFFFFFF)
        #self.setDecimals(16) # cannot do setDecimals here because it will crash the program for... some reason. Have to do it for each instance instead.
        self._numfill = 0
        self._fill_max_val = None
        self.isInt = False
        self.isValueChangedAuto = False # Whether or not the user directly modified the spinbox using the UI
        self.acceptedSymbols = ["-", "{", "}", *lib.datconv.symbols]
        #self.setCorrectionMode(self.CorrectionMode.CorrectToNearestValue)
        if self.dynamic_base:
            self.getMainWindow().field_base.editingFinished.connect(lambda: self.updateBase())
            self.getMainWindow().checkbox_alphanumeric.toggled.connect(lambda: self.updateBase())
            self.updateBase(True)

    def fixup(self, str):
        return super().fixup(str)

    def validate(self, input, pos): # hijack validator to accept alphanumeric values
        input2 = input.upper()
        #print("input: " + input)
        for c in self.acceptedSymbols:
            input2 = input2.replace(c, "")
        if input2 == "":
            #print("valid input detected: " + input)
            return (QtGui.QValidator.State.Acceptable, input, pos)
        else:
            #print("invalid input detected: " + input)
            return (QtGui.QValidator.State.Invalid, input, pos)

    def textFromValue(self, value): # overwrite of existing function with 2 args that determines how value is displayed inside spinbox
        numfill = self._numfill
        if value < 0:
            numfill += 1
        if self.isInt:
            if "." in self.acceptedSymbols:
                self.acceptedSymbols.remove(".")
            return lib.datconv.numToStr(int(value), self.numbase, self.alphanum).zfill(numfill)
        else:
            if not "." in self.acceptedSymbols:
                self.acceptedSymbols.append(".")
            return lib.datconv.numToStr(value, self.numbase, self.alphanum).zfill(numfill)
    
    def valueFromText(self, text):
        if self.isInt:
            return int(lib.datconv.strToNum(text, self.numbase))
        else:
            return float(lib.datconv.strToNum(text, self.numbase))
    
    def value(self):
        return int(super().value()) if self.isInt else super().value()
    
    def minimum(self):
        return int(super().minimum()) if self.isInt else super().minimum()

    def maximum(self):
        return int(super().maximum()) if self.isInt else super().maximum()

    def setValue(self, val: float | int):
        self.isValueChangedAuto = True
        super().setValue(val)
        self.isValueChangedAuto = False

    
    def getMainWindow(self):
        if hasattr(self.window(), "rom"):
            return self.window()
        else:
            return self.window().parent()

    def set_numfill(self, fill: int, base: int=16, update: bool=False):
        if fill == 0:
            self._numfill = 0
        else:
            if self._fill_max_val is None or not update:
                self._fill_max_val = (base**fill) - 1
            if self.numbase == base:
                self._numfill = fill
            else:
                self._numfill = len(lib.datconv.numToBase(self._fill_max_val, self.numbase, decimals=0))
      
    def updateBase(self, init=False):
        numbase_old = self.numbase
        self.alphanum = self.getMainWindow().displayAlphanumeric
        self.numbase = self.getMainWindow().displayBase
        if not init:
            self.set_numfill(self._numfill, numbase_old, update=True)
        self.setValue(self.value())
        #print(f"BetterSpinBox {self.text()} repaint {self.getMainWindow(), self.getMainWindow().displayBase}")

class LabeledSpinBox(QtWidgets.QWidget):
    def __init__(self, *args, labelText=None, labelFirst=True, Vertical=False, isInt=False, **kwargs):
        super().__init__(*args, **kwargs)
        self.sb = BetterSpinBox(self.getMainWindow())
        self.valueChanged = self.sb.valueChanged
        self.sb.isInt = isInt
        if Vertical:
                self.setLayout(QtWidgets.QVBoxLayout())
        else:
            self.setLayout(QtWidgets.QHBoxLayout())
        self.layout().setAlignment(QtCore.Qt.AlignmentFlag.AlignBaseline)
        self.layout().setContentsMargins(0,0,0,0)
        self.label = None
        if labelText is not None:
            self.label = QtWidgets.QLabel(labelText)
            if labelFirst:
                if Vertical:
                    self.label.setAlignment(QtCore.Qt.AlignmentFlag.AlignHCenter)
                else:
                    self.label.setAlignment(QtCore.Qt.AlignmentFlag.AlignRight)
                self.layout().addWidget(self.label)
                self.layout().addWidget(self.sb)
            else:
                if Vertical:
                    self.label.setAlignment(QtCore.Qt.AlignmentFlag.AlignHCenter)
                else:
                    self.label.setAlignment(QtCore.Qt.AlignmentFlag.AlignLeft)
                self.layout().addWidget(self.sb)
                self.layout().addWidget(self.label)
        else:
            self.layout().addWidget(self.sb)

    def setDecimals(self, prec: int):
        self.sb.setDecimals(prec)

    def setFont(self, a0: QtGui.QFont):
        self.sb.setFont(a0)
        return super().setFont(a0)

    def setMaximum(self, max: float):
        self.sb.setMaximum(max)

    def setMinimum(self, min: float):
        self.sb.setMinimum(min)

    def setRange(self, min: float, max: float):
        self.sb.setRange(min, max)

    def setValue(self, value: float | int):
        self.sb.setValue(value)
    
    def set_numfill(self, fill: int, base: int=16, update: bool=False):
        self.sb.set_numfill(fill, base=base, update=update)

    def value(self):
        return self.sb.value()

    def blockSignals(self, b):
        self.sb.blockSignals(b)
        return super().blockSignals(b)
        
    def getMainWindow(self):
        if hasattr(self.window(), "rom"):
            return self.window()
        else:
            return self.window().parent()

class LongTextEdit(QtWidgets.QPlainTextEdit):
    def __init__(self, *args, charmap=lib.dialogue.CHARMAP_DIALOGUE_ZX_EN, **kwargs):
        super().__init__(*args, **kwargs)
        self.charmap = charmap # needs to be updated externally each time a new charmap is used
    
    def getMainWindow(self):
        if hasattr(self.window(), "rom"):
            return self.window()
        else:
            return self.window().parent()
        
    def page_charcount(self):
        return int(int(self.width()/self.fontMetrics().averageCharWidth() - 1)*self.page_linecount()/2)
    
    def page_linecount(self):
        return int(self.height()/self.fontMetrics().lineSpacing() - 1)

    def contextMenuOpen(self): #quick menu to insert special values in dialogue file
        self.context_menu = QtWidgets.QMenu(self)
        self.context_menu.setGeometry(self.cursor().pos().x(), self.cursor().pos().y(), 50, 50)
        for char_index in range(0xF1, 0x100):
            self.context_menu.addAction(f"{lib.datconv.numToStr(char_index,
                                                                self.getMainWindow().displayBase,
                                                                self.getMainWindow().displayAlphanumeric).zfill(2)} - {self.charmap.get_byte_mapping(bytearray([char_index, 0x00, 0x00]))[0]}")
        action2 = self.context_menu.exec()
        if action2 is not None:
            self.insertPlainText(action2.text()[action2.text().find(" - ")+3:])

    def mousePressEvent(self, event: QtCore.QEvent): #redefine mouse press to insert custom code on right click
        if event.type() == QtCore.QEvent.Type.MouseButtonPress:
            super(LongTextEdit, self).mousePressEvent(event)
            if event.button() == QtCore.Qt.MouseButton.RightButton: # execute different code if right click
                self.contextMenuOpen()

class LabeledSlider(QtWidgets.QWidget): # https://stackoverflow.com/a/54819051
    def __init__(self, parent, minimum, maximum, interval=1, orientation=QtCore.Qt.Orientation.Horizontal, labels=None):
        super(LabeledSlider, self).__init__(parent=parent)

        levels=range(minimum, maximum+interval, interval)
        if labels is not None:
            if not isinstance(labels, (tuple, list)):
                raise Exception("<labels> is a list or tuple.")
            if len(labels) != len(levels):
                raise Exception("Size of <labels> doesn't match levels.")
            self.levels=list(zip(levels,labels))
        else:
            self.levels=list(zip(levels,map(str,levels)))

        if orientation==QtCore.Qt.Orientation.Horizontal:
            self.setLayout(QtWidgets.QVBoxLayout(self))
        elif orientation==QtCore.Qt.Orientation.Vertical:
            self.setLayout(QtWidgets.QHBoxLayout(self))
        else:
            raise Exception("<orientation> wrong.")

        # gives some space to print labels
        self.left_margin=10
        self.top_margin=10
        self.right_margin=10
        self.bottom_margin=10

        self.layout().setContentsMargins(self.left_margin,self.top_margin,
                self.right_margin,self.bottom_margin)

        self.sl=QtWidgets.QSlider(orientation, self)
        self.sl.setMinimum(minimum)
        self.sl.setMaximum(maximum)
        self.sl.setValue(minimum)
        if orientation==QtCore.Qt.Orientation.Horizontal:
            self.sl.setTickPosition(QtWidgets.QSlider.TickPosition.TicksBelow)
        else:
            self.sl.setTickPosition(QtWidgets.QSlider.TickPosition.TicksLeft)
        self.sl.setTickInterval(interval)
        self.sl.setSingleStep(1)

        self.layout().addWidget(self.sl)

    def setLabels(self, labels: list[str]):
        for i in range(len(self.levels)):
            self.levels[i] = (self.levels[i][0], labels[i])
        self.repaint()

    def paintEvent(self, e):

        super(LabeledSlider,self).paintEvent(e)

        style=self.sl.style()
        painter=QtGui.QPainter(self)
        st_slider=QtWidgets.QStyleOptionSlider()
        st_slider.initFrom(self.sl)
        st_slider.orientation=self.sl.orientation()

        length=style.pixelMetric(QtWidgets.QStyle.PixelMetric.PM_SliderLength, st_slider, self.sl)
        available=style.pixelMetric(QtWidgets.QStyle.PixelMetric.PM_SliderSpaceAvailable, st_slider, self.sl)

        for v, v_str in self.levels:

            # get the size of the label
            rect=painter.drawText(QtCore.QRect(), QtCore.Qt.TextFlag.TextDontPrint, v_str)

            if self.sl.orientation()==QtCore.Qt.Orientation.Horizontal:
                # I assume the offset is half the length of slider, therefore
                # + length//2
                x_loc=QtWidgets.QStyle.sliderPositionFromValue(self.sl.minimum(),
                        self.sl.maximum(), v, available)+length//2

                # left bound of the text = center - half of text width + L_margin
                left=x_loc-rect.width()//2+self.left_margin
                bottom=self.rect().bottom()

                # enlarge margins if clipping
                if v==self.sl.minimum():
                    if left<=0:
                        self.left_margin=rect.width()//2-x_loc
                    if self.bottom_margin<=rect.height():
                        self.bottom_margin=rect.height()

                    self.layout().setContentsMargins(self.left_margin, self.top_margin, self.right_margin, self.bottom_margin)

                if v==self.sl.maximum() and rect.width()//2>=self.right_margin:
                    self.right_margin=rect.width()//2
                    self.layout().setContentsMargins(self.left_margin, self.top_margin, self.right_margin, self.bottom_margin)

            else:
                y_loc=QtWidgets.QStyle.sliderPositionFromValue(self.sl.minimum(), self.sl.maximum(), v, available, upsideDown=True)

                bottom=y_loc+length//2+rect.height()//2+self.top_margin-3
                # there is a 3 px offset that I can't attribute to any metric

                left=self.left_margin-rect.width()
                if left<=0:
                    self.left_margin=rect.width()+2
                    self.layout().setContentsMargins(self.left_margin, self.top_margin, self.right_margin, self.bottom_margin)

            pos=QtCore.QPoint(left, bottom)
            painter.drawText(pos, v_str)

        return


try:
    from PyQt6 import QtOpenGLWidgets
    import OpenGL.GL as gl
    from OpenGL import GLU
    from OpenGL.arrays import vbo
    import numpy as np
    import math
    texture = """
--------
--------
-----#--
-##--#--
--------
-#----#-
--####--
--------
""".replace("\n", "")
    np_texture = np.zeros((64*3), dtype=np.uint8)
    for i, p in enumerate(texture):
        v = 255 if p == "#" else 0
        np_texture[i*3+0] = v
        np_texture[i*3+1] = v
        np_texture[i*3+2] = 64
    texture_width = 8
    texture_height = 8


    class View3D(QtOpenGLWidgets.QOpenGLWidget):
        def __init__(self, parent=None):
            self.isUsable = True
            self.parent = parent
            QtOpenGLWidgets.QOpenGLWidget.__init__(self, parent)
            self.keys = []
            self.key_delays = []
            self.timer = QtCore.QTimer(self)
            self.timer.timeout.connect(self.process_keys)
            self.timer.start(40)
            self.setFocusPolicy(QtCore.Qt.FocusPolicy.ClickFocus)
            self.setStatusTip("Controls: WASD=Rotation, QE=Zoom out/in, R=Preview initial view")
            self.renderInstructions = []
            self.distance = 1
            self.turnH = math.pi/2
            self.turnV = 0
            self.eye_pos = [0, 0, 1]
            self.target_pos = [0, 0, 0]
            self.up_vector = [0, 1, 0]
            self.texture_id = None
            self.viewport_width = None
            self.viewport_height = None
    
        def keyPressEvent(self, a0):
            if not a0.isAutoRepeat():
                self.keys.append(a0.key())
                self.key_delays.append(5)
                self.process_keys(True)
            #print(self.keys)
            return super().keyPressEvent(a0)

        def keyReleaseEvent(self, a0):
            if not a0.isAutoRepeat() and a0.key() in self.keys:
                self.key_delays.pop(self.keys.index(a0.key()))
                self.keys.remove(a0.key())
            return super().keyReleaseEvent(a0)
        
        def isKeyFiring(self, key:QtCore.Qt.Key, press=False):
            return bool(key in self.keys and (self.key_delays[self.keys.index(key)] <= 0 or press))
    
        def areKeysFiring(self, keys:list[QtCore.Qt.Key], press=False):
            key_found = None
            for key in keys:
                if key in self.keys:
                    key_found = key
                    break
            return self.isKeyFiring(key_found, press=True)

        def process_keys(self, press=False):
            if self.keys:
                for i in range(len(self.key_delays)):
                    self.key_delays[i] -= 1
                if self.areKeysFiring([QtCore.Qt.Key.Key_W, QtCore.Qt.Key.Key_Up], press):
                    self.turnV += 0.1
                if self.areKeysFiring([QtCore.Qt.Key.Key_S, QtCore.Qt.Key.Key_Down], press):
                    self.turnV -= 0.1
                if self.areKeysFiring([QtCore.Qt.Key.Key_D, QtCore.Qt.Key.Key_Right], press):
                    self.turnH -= 0.1
                if self.areKeysFiring([QtCore.Qt.Key.Key_A, QtCore.Qt.Key.Key_Left], press):
                    self.turnH += 0.1
                if self.areKeysFiring([QtCore.Qt.Key.Key_E, QtCore.Qt.Key.Key_ZoomIn], press):
                    self.distance -= 0.1
                if self.areKeysFiring([QtCore.Qt.Key.Key_Q, QtCore.Qt.Key.Key_ZoomOut], press):
                    self.distance += 0.1
                self.eye_pos[1] = self.distance*math.sin(self.turnV)
                self.eye_pos[2] = self.distance*math.sin(self.turnH)*math.cos(self.turnV)
                self.eye_pos[0] = self.distance*math.cos(self.turnH)*math.cos(self.turnV)
                self.up_vector[1] = 1 if ((self.turnV / (2*math.pi) + 0.25) % 1) < 0.5 else -1
                if QtCore.Qt.Key.Key_R in self.keys:
                    self.eye_pos = [0, 0, 1]
                    self.up_vector = [0, 1, 0]
                self.update()
    
        def initializeGL(self):
            # initialize the screen to black
            gl.glClearColor(0, 0, 0, 255)
            # enable depth testing
            gl.glEnable(gl.GL_DEPTH_TEST)
    
        def resetView(self):
            self.distance = 1
            self.turnH = math.pi/2
            self.turnV = 0
            self.eye_pos = [0, 0, 1]
            self.up_vector = [0, 1, 0]

        def loadModel(self, commands:list[int], params:list[int]):
            self.renderInstructions.clear()
            self.resetView()
            print(commands)
            #print(params)

            is_textured = False
            is_lighted = False

            for command, param in zip(commands, params):
                if command == 0x20: # VERTEX COLOR
                    word = int.from_bytes(param[0x00:0x02], 'little')
                    r = word & 0x1f
                    g = (word >> 5) & 0x1f
                    b = (word >> 10) & 0x1f
                    self.renderInstructions.append((gl.glColor3f,
                        r / 0x1f,
                        g / 0x1f,
                        b / 0x1f
                    ))
                elif command == 0x21: # NORMAL VECTOR
                    is_lighted = True
                    dword = int.from_bytes(param[0x00:0x04], 'little')
                    x = dword & 0x1ff
                    x = x*-1 if (dword >> 9) & 1 else x
                    y = (dword >> 10) & 0x1ff
                    y = y*-1 if (dword >> 19) & 1 else y
                    z = (dword >> 20) & 0x1ff
                    z = z*-1 if (dword >> 29) & 1 else z
                    self.renderInstructions.append((gl.glNormal3f,
                        x / 0x1ff,
                        y / 0x1ff,
                        z / 0x1ff
                    ))
                elif command == 0x22: # UV COORDINATES
                    is_textured = True
                    self.renderInstructions.append((gl.glTexCoord2f,
                        int.from_bytes(param[0x00:0x02], 'little', signed=True) / 0x10000,
                        int.from_bytes(param[0x02:0x04], 'little', signed=True) / 0x10000
                    ))
                elif command == 0x23: # XYZ COORDINATES
                    self.renderInstructions.append((gl.glVertex3f,
                        int.from_bytes(param[0x00:0x02], 'little', signed=True) / 0x10000,
                        int.from_bytes(param[0x02:0x04], 'little', signed=True) / 0x10000,
                        int.from_bytes(param[0x04:0x06], 'little', signed=True) / 0x10000
                    ))
                elif command == 0x40: # BEGIN_VTXS
                    self.renderInstructions.append((gl.glBegin,
                        [gl.GL_TRIANGLES, gl.GL_QUADS, gl.GL_TRIANGLE_STRIP, gl.GL_QUAD_STRIP][param[0]]
                    ))
                elif command == 0x41: # END_VTXS
                    self.renderInstructions.append((gl.glEnd,
                    ))


            if is_textured:
                gl.glEnable(gl.GL_TEXTURE_2D)

                self.texture_id = gl.glGenTextures(1)
                gl.glBindTexture(gl.GL_TEXTURE_2D, self.texture_id)
                gl.glTexImage2D(
                    gl.GL_TEXTURE_2D, 0, gl.GL_RGB, 
                    texture_width, texture_height, 0, 
                    gl.GL_BGR, gl.GL_UNSIGNED_BYTE, np_texture)
        
                gl.glTexParameteri(gl.GL_TEXTURE_2D, gl.GL_TEXTURE_MAG_FILTER, gl.GL_NEAREST)
                gl.glTexParameteri(gl.GL_TEXTURE_2D, gl.GL_TEXTURE_MIN_FILTER, gl.GL_NEAREST)
            else:
                gl.glDisable(gl.GL_TEXTURE_2D)

            if is_lighted:
                gl.glEnable(gl.GL_LIGHTING)
                gl.glEnable(gl.GL_LIGHT0)
                self.renderInstructions.append((gl.glLight,
                    gl.GL_LIGHT0,
                    gl.GL_POSITION,
                    (5, 5, 5, 1)
                ))
                self.renderInstructions.append((gl.glLight,
                    gl.GL_LIGHT0,
                    gl.GL_AMBIENT,
                    (0, 0, 0, 1)
                ))
                self.renderInstructions.append((gl.glLight,
                    gl.GL_LIGHT0,
                    gl.GL_DIFFUSE,
                    (1, 1, 1, 1)
                ))
            else:
                gl.glDisable(gl.GL_LIGHTING)
                gl.glDisable(gl.GL_LIGHT0)
            print(len(commands),len(params))
            self.update()
    

        def resizeGL(self, width, height):
            self.viewport_width = width
            self.viewport_height = height


        def paintGL(self):
            gl.glViewport(0, 0, self.viewport_width, self.viewport_height)
            gl.glMatrixMode(gl.GL_PROJECTION)
            gl.glLoadIdentity()
            aspect = self.viewport_width / float(self.viewport_height)
            GLU.gluPerspective(45.0, aspect, 0.01, 100.0)
            gl.glMatrixMode(gl.GL_MODELVIEW)
    
            gl.glLoadIdentity()
            GLU.gluLookAt(*self.eye_pos, *self.target_pos, *self.up_vector)

            gl.glClear(gl.GL_COLOR_BUFFER_BIT | gl.GL_DEPTH_BUFFER_BIT)
    
            # Add rendering code here!
            #print(len(self.renderInstructions))
            for instruction in self.renderInstructions:
                #print(instruction)
                instruction[0](*instruction[1:])
except ImportError:
    print("Could not load 3d rendering features")
    class View3D(QtWidgets.QWidget):
        def __init__(self, *args):
            super().__init__(*args)
            self.isUsable = False