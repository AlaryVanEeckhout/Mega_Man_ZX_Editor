
import ndspy.lz10
from lib import common

SCREEN_WIDTH = 256
SCREEN_HEIGHT = 192

class File(common.File):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.level_offset_rom = self.address_list[0][0]
        self.level_offset_attr = self.address_list[0][1] # compression indicator
        self.gfx_offset_rom = self.address_list[1][0]
        self.gfx_offset_attr = self.address_list[1][1]
        self.pal_offset_rom = self.address_list[2][0]
        self.pal_offset_attr = self.address_list[2][1]
        self.levels: list[Level] = []
        try:
            self.level = Level(self.data[self.level_offset_rom:self.gfx_offset_rom], self.level_offset_attr == 0x80)
            self.levels.append(self.level)
        except TypeError:
                print("failed to load normal level")
        if self.entryCount == 7:
            # Model PX and LX scanner map data
            try:
                self.level_radar = Level(self.data[self.address_list[6][0]:], self.address_list[6][1] == 0x80)
                self.levels.append(self.level_radar)
            except TypeError:
                print("failed to load radar level")
            

    def headerToBytes(self):
        self.data = bytearray()
        self.data += int.to_bytes(self.entryCount, 4, 'little')
        self.data += int.to_bytes(self.level_offset_rom, 3, 'little')
        self.data += int.to_bytes(0x80 if self.level.compressed else 0x00, 1, 'little')
        self.data += int.to_bytes(self.gfx_offset_rom, 3, 'little')
        self.data += int.to_bytes(self.gfx_offset_attr, 1, 'little')
        self.data += int.to_bytes(self.pal_offset_rom, 3, 'little')
        self.data += int.to_bytes(self.pal_offset_attr, 1, 'little')
        if self.entryCount == 7:
            # placeholder for when the pointers will have unique variable names
            self.data += int.to_bytes(self.address_list[3][0], 3, 'little') # sky mapping?
            self.data += int.to_bytes(self.address_list[3][1], 1, 'little')
            self.data += int.to_bytes(self.address_list[4][0], 3, 'little') # animated palettes
            self.data += int.to_bytes(self.address_list[4][1], 1, 'little')
            self.data += int.to_bytes(self.address_list[5][0], 3, 'little') # palette animations
            self.data += int.to_bytes(self.address_list[5][1], 1, 'little')
            self.data += int.to_bytes(self.address_list[6][0], 3, 'little') # radar level
            self.data += int.to_bytes(0x80 if self.level_radar.compressed else 0x00, 1, 'little')
        self.data += int.to_bytes(self.fileSize, 4, 'little')
        return bytes(self.data)

class Overlay:
    def __init__(self, data: bytes, baseRAMAddress: int, RAMAddressDict: dict[str, list[int]], RAMAddressDictIndex: int, entitynamedict: dict[str, dict]={}, extraRAMAddressDict: dict[str, int]={}):
        self.data = data
        self.RAMAddress = baseRAMAddress

        self.struct_RAMAddress = RAMAddressDict["level"][RAMAddressDictIndex]
        self.struct_address = self.getFileAddress(self.struct_RAMAddress)
        self.entityPrel_RAMaddress = RAMAddressDict["entity prel"][RAMAddressDictIndex]
        self.entityPrel_address = self.getFileAddress(self.entityPrel_RAMaddress)
        self.entityCoord_RAMAddress = RAMAddressDict["entity coord"][RAMAddressDictIndex]
        self.entityCoord_address = self.getFileAddress(self.entityCoord_RAMAddress)
        self.entitySlot_RAMAddress = RAMAddressDict["entity slot"][RAMAddressDictIndex]
        self.entitySlot_address = self.getFileAddress(self.entitySlot_RAMAddress)


        print(f"Level overlay at 0x{self.struct_RAMAddress:08X}")
        if self.struct_RAMAddress == 0: return

        self.subarea_id = int.from_bytes(self.data[self.struct_address+0x00:self.struct_address+0x04], byteorder='little')
        self.routineTable_RAMAddress = int.from_bytes(self.data[self.struct_address+0x04:self.struct_address+0x08], byteorder='little')
        self.routineTable_address = self.getFileAddress(self.routineTable_RAMAddress)
        self.routine_RAMAddressTable = [
            int.from_bytes(self.data[self.routineTable_address+0x00:self.routineTable_address+0x04], byteorder='little'),
            int.from_bytes(self.data[self.routineTable_address+0x04:self.routineTable_address+0x08], byteorder='little'),
            int.from_bytes(self.data[self.routineTable_address+0x08:self.routineTable_address+0x0C], byteorder='little'),
            int.from_bytes(self.data[self.routineTable_address+0x0C:self.routineTable_address+0x10], byteorder='little')
        ]
        self.offset_bldalpha = self.data.find(bytes(0x2)+(extraRAMAddressDict["level alpha"]+0x2).to_bytes(0x4, 'little')) - 0x2
        self.offset_bldcnt = self.data[:self.offset_bldalpha].rfind(bytes(0x2)+extraRAMAddressDict["level alpha"].to_bytes(0x4, 'little')) - 0x2
        self.alpha_blending = bool(self.data[self.offset_bldcnt] & 0x40)
        self.tilesetName_RAMAddress = int.from_bytes(self.data[self.struct_address+0x08:self.struct_address+0x10], byteorder='little')
        self.tilesetName_address = self.getFileAddress(self.tilesetName_RAMAddress)
        if self.tilesetName_RAMAddress != 0:
            self.tilesetName = data[self.tilesetName_address:self.tilesetName_address+0x08].decode().replace("\x00", "")
        else:
            self.tilesetName = ""
        self.screenLayout0_RAMAddress = int.from_bytes(self.data[self.struct_address+0x10:self.struct_address+0x14], byteorder='little')
        self.screenLayout0_address = self.getFileAddress(self.screenLayout0_RAMAddress)
        self.screenLayout1_RAMAddress = int.from_bytes(self.data[self.struct_address+0x14:self.struct_address+0x18], byteorder='little')
        self.screenLayout1_address = self.getFileAddress(self.screenLayout1_RAMAddress)
        self.screenLayout2_RAMAddress = int.from_bytes(self.data[self.struct_address+0x18:self.struct_address+0x1C], byteorder='little')
        self.screenLayout2_address = self.getFileAddress(self.screenLayout2_RAMAddress)
        self.screenLayout3_RAMAddress = int.from_bytes(self.data[self.struct_address+0x1C:self.struct_address+0x20], byteorder='little')
        self.screenLayout3_address = self.getFileAddress(self.screenLayout3_RAMAddress)
        self.screenLayout_radar_RAMAddress = int.from_bytes(self.data[self.struct_address+0x20:self.struct_address+0x24], byteorder='little')
        self.screenLayout_radar_address = self.getFileAddress(self.screenLayout_radar_RAMAddress)
        #self.unk_stuff = self.data[self.struct_address+0x28:self.struct_address+0x34]
        self.layout_bg_list = [ # 01 12 24 38 = BGs 0-3 (?)
            int.from_bytes(self.data[self.struct_address+0x28:self.struct_address+0x2C], byteorder='little'),
            int.from_bytes(self.data[self.struct_address+0x2C:self.struct_address+0x30], byteorder='little'),
            int.from_bytes(self.data[self.struct_address+0x30:self.struct_address+0x34], byteorder='little'),
            int.from_bytes(self.data[self.struct_address+0x34:self.struct_address+0x38], byteorder='little')
        ]
        for value in self.layout_bg_list:
            assert value in [0x01, 0x12, 0x24, 0x38], "Invalid Background layer IDs"
        self.layout_depth_list = [ # 1 = foreground, 2 = main, 3 = background; a.k.a. background priority
            int.from_bytes(self.data[self.struct_address+0x38:self.struct_address+0x3C], byteorder='little'),
            int.from_bytes(self.data[self.struct_address+0x3C:self.struct_address+0x40], byteorder='little'),
            int.from_bytes(self.data[self.struct_address+0x40:self.struct_address+0x44], byteorder='little'),
            int.from_bytes(self.data[self.struct_address+0x44:self.struct_address+0x48], byteorder='little')
        ]
        for value in self.layout_depth_list:
            assert value <= 3, "Invalid Background priority values"
        self.layout_offset_list = [ # 00 = XX--,  10 = --X-, 20 = ---X, 30 = ??? (?)
            int.from_bytes(self.data[self.struct_address+0x48:self.struct_address+0x4C], byteorder='little'),
            int.from_bytes(self.data[self.struct_address+0x4C:self.struct_address+0x50], byteorder='little'),
            int.from_bytes(self.data[self.struct_address+0x50:self.struct_address+0x54], byteorder='little'),
            int.from_bytes(self.data[self.struct_address+0x54:self.struct_address+0x58], byteorder='little')
        ]
        self.layout_parallax_list = [ # int32: amount of pixels/256 the camera moves by for an entire screen
            [int.from_bytes(self.data[self.struct_address+0x88:self.struct_address+0x8C], byteorder='little', signed=True), int.from_bytes(self.data[self.struct_address+0x8C:self.struct_address+0x90], byteorder='little', signed=True)],
            [int.from_bytes(self.data[self.struct_address+0x90:self.struct_address+0x94], byteorder='little', signed=True), int.from_bytes(self.data[self.struct_address+0x94:self.struct_address+0x98], byteorder='little', signed=True)],
            [int.from_bytes(self.data[self.struct_address+0x98:self.struct_address+0x9C], byteorder='little', signed=True), int.from_bytes(self.data[self.struct_address+0x9C:self.struct_address+0xA0], byteorder='little', signed=True)],
            [int.from_bytes(self.data[self.struct_address+0xA0:self.struct_address+0xA4], byteorder='little', signed=True), int.from_bytes(self.data[self.struct_address+0xA4:self.struct_address+0xA8], byteorder='little', signed=True)]
        ]
        self.unk_offset0 = int.from_bytes(self.data[self.struct_address+0xC0:self.struct_address+0xC4], byteorder='little', signed=True)
        self.unk_offset1 = int.from_bytes(self.data[self.struct_address+0xC4:self.struct_address+0xC8], byteorder='little', signed=True)
        self.map_tilesetOffset_RAMAddress = int.from_bytes(self.data[self.struct_address+0xC8:self.struct_address+0xCC], byteorder='little') # looks like tileset offset slot IDs or something
        self.map_tilesetOffset_address = self.getFileAddress(self.map_tilesetOffset_RAMAddress)
        self.tableEC_RAMAddress = int.from_bytes(self.data[self.struct_address+0xEC:self.struct_address+0xF0], byteorder='little')
        self.map_behavior_RAMAddress = int.from_bytes(self.data[self.struct_address+0xF0:self.struct_address+0xF4], byteorder='little') # maybe?
        self.map_behavior_address = self.getFileAddress(self.map_behavior_RAMAddress)
        self.screenLayout_camera_RAMAddress = int.from_bytes(self.data[self.struct_address+0xF4:self.struct_address+0xF8], byteorder='little')
        self.screenLayout_camera_address = self.getFileAddress(self.screenLayout_camera_RAMAddress)

        print(f"Sub-area ID: {self.subarea_id:00X}")
        print(f"Routine table: {[f"{addr:08X}" for addr in self.routine_RAMAddressTable]}")
        print(f"0x{self.screenLayout0_RAMAddress:08X}: layout0")
        self.screenLayout0 = ScreenLayout(self.data, self.screenLayout0_address, id=0)
        print(f"0x{self.screenLayout1_RAMAddress:08X}: layout1")
        self.screenLayout1 = ScreenLayout(self.data, self.screenLayout1_address, id=1)
        print(f"0x{self.screenLayout2_RAMAddress:08X}: layout2")
        self.screenLayout2 = ScreenLayout(self.data, self.screenLayout2_address, id=2)
        print(f"0x{self.screenLayout3_RAMAddress:08X}: layout3")
        self.screenLayout3 = ScreenLayout(self.data, self.screenLayout3_address, id=3)
        print(f"0x{self.screenLayout_radar_RAMAddress:08X}: layout radar")
        self.screenLayout_radar = ScreenLayout(self.data, self.screenLayout_radar_address)
        print(f"0x{self.map_tilesetOffset_RAMAddress:08X}: map tilesetOffset")
        self.map_tilesetOffset = ScreenMap(self.data, self.map_tilesetOffset_address)
        print(f"0x{self.tableEC_RAMAddress:08X}: table with pointer to static data")
        print(f"0x{self.map_behavior_RAMAddress:08X}: map behavior (?)")
        self.map_behavior = ScreenMap(self.data, self.map_behavior_address) # for each value : 0 = invisible, 1 = on, 2 = wrap around?, 3= keep(used for sky map)
        print(f"0x{self.screenLayout_camera_RAMAddress:08X}: layout camera")
        self.screenLayout_camera = ScreenLayout(self.data, self.screenLayout_camera_address, loadReal=False) # width > realWidth for some reason

        print("Entities")
        print(f"preload: 0x{self.entityPrel_RAMaddress:08X}")
        print(f"coord: 0x{self.entityCoord_RAMAddress:08X}")
        print(f"slot: 0x{self.entitySlot_RAMAddress:08X}")

        self.entities = Entities(self.data, self.entityPrel_address, self.entitySlot_address, self.entityCoord_address, entitynamedict)
        print(f"Layout BG list: {[hex(v) for v in self.layout_bg_list]}")
        print(f"Layout depth list: {self.layout_depth_list}")
        print(f"Layout offset list: {self.layout_offset_list}")
        print(f"unk: {self.unk_offset0, self.unk_offset1}")
        print(f"cnt: {self.offset_bldcnt:08X}, alpha: {self.offset_bldalpha:08X}")
        print(f"cnt: {self.data[self.offset_bldcnt:self.offset_bldcnt+0x08].hex()}, alpha: {self.data[self.offset_bldalpha:self.offset_bldalpha+0x08].hex()}")

    def getFileAddress(self, RAMAddress: int):
        return RAMAddress - self.RAMAddress

    def layoutFromID(self, id: int):
        layout_list = [self.screenLayout0, self.screenLayout1, self.screenLayout2, self.screenLayout3]
        return layout_list[id]

    def getBGLayer(self, layout_id: int):
        return (self.layout_bg_list[layout_id] & 0xF0) >> 4

    def isLayoutAlpha(self, layout_id: int):
        return bool(self.alpha_blending and self.data[self.offset_bldcnt] & (1 << self.getBGLayer(layout_id)))

    def isLayoutAlphaBack(self, layout_id: int):
        return bool(self.alpha_blending and self.data[self.offset_bldcnt+1] & (1 << self.getBGLayer(layout_id)))

    def getLayoutAlpha(self, layout_id: int):
        if self.isLayoutAlpha(layout_id):
            return self.data[self.offset_bldalpha]/0x10
        else:
            return 1.0

    def getLayoutAlphaBack(self, layout_id: int):
            if self.isLayoutAlphaBack(layout_id):
                return self.data[self.offset_bldalpha+1]/0x10
            else:
                return 1.0
    
    def toBytes(self):
        # Table
        self.data[self.struct_address+0x00:self.struct_address+0x04] = int.to_bytes(self.subarea_id, 4, 'little')
        tilesetName_bin = self.tilesetName.encode()
        tilesetName_bin += bytes(0x08-len(tilesetName_bin))
        print(tilesetName_bin)
        self.data[self.tilesetName_address:self.tilesetName_address+0x08] = tilesetName_bin
        # Layout lists
        for index, offset in enumerate(range(0x88, 0xA8, 0x4)):
            print(index, hex(offset))
            print(self.layout_parallax_list[index//2][index%2])
            self.data[self.struct_address+offset:self.struct_address+offset+0x4] = int.to_bytes(self.layout_parallax_list[index//2][index%2], 0x4, 'little', signed=True)
        # Layouts
        screenLayout0_bin = self.screenLayout0.data
        self.data[self.screenLayout0_address:self.screenLayout0_address+len(screenLayout0_bin)] = self.screenLayout0.toBytes()
        screenLayout1_bin = self.screenLayout1.data
        self.data[self.screenLayout1_address:self.screenLayout1_address+len(screenLayout1_bin)] = self.screenLayout1.toBytes()
        screenLayout2_bin = self.screenLayout2.data
        self.data[self.screenLayout2_address:self.screenLayout2_address+len(screenLayout2_bin)] = self.screenLayout2.toBytes()
        screenLayout3_bin = self.screenLayout3.data
        self.data[self.screenLayout3_address:self.screenLayout3_address+len(screenLayout3_bin)] = self.screenLayout3.toBytes()
        if self.screenLayout_radar_RAMAddress > 0: # debug room doesn't have one
            screenLayout_radar_bin = self.screenLayout_radar.data
            self.data[self.screenLayout_radar_address:self.screenLayout_radar_address+len(screenLayout_radar_bin)] = self.screenLayout_radar.toBytes()
        screenLayout_camera_bin = self.screenLayout_camera.data
        self.data[self.screenLayout_camera_address:self.screenLayout_camera_address+len(screenLayout_camera_bin)] = self.screenLayout_camera.toBytes()
        map_tilesetOffset_bin = self.map_tilesetOffset.data
        self.data[self.map_tilesetOffset_address:self.map_tilesetOffset_address+len(map_tilesetOffset_bin)] = self.map_tilesetOffset.toBytes()
        map_behavior_bin = self.map_behavior.data
        self.data[self.map_behavior_address:self.map_behavior_address+len(map_behavior_bin)] = self.map_behavior.toBytes()
        # Entities
        if hasattr(self.entities, "slots"):
            slots_bin = self.entities.slots.data
            self.data[self.entitySlot_address:self.entitySlot_address+len(slots_bin)] = self.entities.slots.toBytes()
        if hasattr(self.entities, "coords"):
            coords_bin = self.entities.coords.data
            self.data[self.entityCoord_address:self.entityCoord_address+len(coords_bin)] = self.entities.coords.toBytes()
        #print(self.data[self.entityCoord_address:self.entityCoord_address+len(coords_bin)].hex())
        #print(self.data[self.entitySlot_address:self.entitySlot_address+len(slots_bin)].hex())
        return self.data
        

class ScreenLayout:
    def __init__(self, data: bytes, address: int, loadReal: bool=True, id: int=None):
        self.realWidth = int.from_bytes(data[address:address+0x01], byteorder='little') # width used to load screens with correct alignment
        self.skip = int.from_bytes(data[address+0x01:address+0x02], byteorder='little') # for tilesetOffset?
        self.width = int.from_bytes(data[address+0x02:address+0x03], byteorder='little') # width of used portion of layout (effective screen space)
        self.height = int.from_bytes(data[address+0x03:address+0x04], byteorder='little')
        self.loadWidth = self.realWidth if loadReal else self.width
        self.size_header = 0x04
        self.size_data = self.loadWidth*self.height
        self.size = self.size_header+self.size_data
        self.data = data[address:address+self.size]
        self.id = id # to distinguish layouts 0-3
        self.layout: list[list[int]] = []
        layoutRow = []
        print(self.realWidth, self.skip, self.width, self.height)

        for i in range(self.size_header, self.size):
            layoutRow.append(int.from_bytes(self.data[i:i+0x01], byteorder='little'))
            if len(layoutRow) == self.loadWidth:
                self.layout.append(layoutRow.copy())
                layoutRow.clear()
        #print([[f"{screenID:02X}" for screenID in row] for row in self.layout])
    
    def toBytes(self):
        new_data = bytearray()
        new_data += int.to_bytes(self.realWidth, 1, 'little')
        new_data += int.to_bytes(self.skip, 1, 'little')
        new_data += int.to_bytes(self.width, 1, 'little')
        new_data += int.to_bytes(self.height, 1, 'little')
        for row in self.layout:
            for col in row:
                new_data += int.to_bytes(col, 1, 'little')
        return new_data

class ScreenMap:
    def __init__(self, data: bytes, address: int, id: int=None):
        self.SIZE_HEADER = 0x08
        self.shift = int.from_bytes(data[address:address+0x02], byteorder='little') # a value, generally 2-6, ??
        self.mask = int.from_bytes(data[address+0x02:address+0x04], byteorder='little') # for the layout it applies to?
        self.width = int.from_bytes(data[address+0x04:address+0x06], byteorder='little') # matches screen layout width
        self.height = int.from_bytes(data[address+0x06:address+0x08], byteorder='little')
        self.size_data = self.width*self.height*0x02
        self.size = self.SIZE_HEADER+self.size_data
        self.data = data[address:address+self.size]
        self.id = id
        self.layout: list[list[int]] = []
        layoutRow = []
        print(self.shift, self.mask, self.width, self.height)

        for i in range(self.SIZE_HEADER, self.size, 0x02):
            layoutRow.append(int.from_bytes(self.data[i:i+0x02], byteorder='little'))
            if len(layoutRow) == self.width:
                self.layout.append(layoutRow.copy())
                layoutRow.clear()
        #print([[f"{screenID:04X}" for screenID in row] for row in self.layout])
    
    def toBytes(self):
        new_data = bytearray()
        new_data += int.to_bytes(self.shift, 2, 'little')
        new_data += int.to_bytes(self.mask, 2, 'little')
        new_data += int.to_bytes(self.width, 2, 'little')
        new_data += int.to_bytes(self.height, 2, 'little')
        for row in self.layout:
            for col in row:
                new_data += int.to_bytes(col, 2, 'little')
        return new_data

# for convenience
class Entities:
    def __init__(self, data: bytes, entityPrelAddress: int, entitySlotAddress: int, entityCoordAddress: int, namedict: dict[str, dict]):
        self.data = data # the entire overlay data. each object will use it to find its own data
        if entityPrelAddress > 0:
            self.prels = EntityPreloads(self.data, entityPrelAddress)
            print(self.prels.entityList)
        if entityCoordAddress > 0:
            self.coords = EntityCoordinates(self.data, entityCoordAddress)
            #print(self.coords.entityList)
        if entitySlotAddress > 0:
            self.slots = EntitySlots(self.data, entitySlotAddress, namedict)
            print(self.slots.entityList)

class EntityPreloads:
    def __init__(self, data: bytes, address: int):
        self.startOffset = address
        self.endOffset = self.startOffset + data[self.startOffset:].find(bytes.fromhex("FFFFFFFFFFFF0000"))+0x08
        self.data = data[self.startOffset:self.endOffset]
        print(data[self.startOffset:self.endOffset].hex())

        self.entityList: list[dict] = []
        if self.startOffset == 0: return
        for i in range(self.startOffset, self.endOffset, 0x08):
            self.entityList.append({
                "id": int.from_bytes(data[i:i+2], byteorder='little'), # OAM entry (?)
                "id2": int.from_bytes(data[i+2:i+4], byteorder='little'), # secondary id for linked entities?
                "unk4": int.from_bytes(data[i+4:i+5], byteorder='little'), # always 00?
                "unk5": int.from_bytes(data[i+5:i+6], byteorder='little'), # 00 or FF?
                "kind": int.from_bytes(data[i+6:i+7], byteorder='little'), # 00: background; 02: abstract?; 03: enemy.
                "unk7": int.from_bytes(data[i+7:i+8], byteorder='little')}) # always 00?
            #assert self.entityList[-1]["id"] == self.entityList[-1]["id2"]
            
    def toBytes(self):
        raise NotImplementedError

# EntityTemplate/SpawnTemplate of rmz3 decomp
class EntitySlots:
    def __init__(self, data: bytes, address: int, namedict: dict[str, dict]):
        self._address = address
        self._namedict = namedict
        self.entityList: list[dict] = []
        self.nameList: list[dict] = []
        index = 0
        while True:
            entity_data = data[self._address+index*0x0C:self._address+index*0x0C+0x0C]
            if  len(entity_data) != 0x0C or entity_data[0] not in [0x01, 0x02, 0x04, 0x10, 0x11, 0x12, 0x41, 0x50]: # todo: find the correct way to detect structure end
                print("slot data ends before:", entity_data.hex())
                break
            self.entityList.append({
                "flag": entity_data[0], # might be some kind of bitmask: 0x01 respawns, 0x02 for collectibles(?), 0x40 is used sometimes...
                "kind": entity_data[1],
                "subkind": entity_data[2],
                "role": entity_data[3],
                "modifier": entity_data[4],
                "unk5": entity_data[5],
                "unk6": entity_data[6], # a count for something
                "unk7": entity_data[7],
                "unk8": entity_data[8], # 0x00 or 0xFF
                "unk9": entity_data[9],
                "unkA": entity_data[10],
                "unkB": entity_data[11],
            })
            self.nameList.append({})
            self._updateNameFromData(index, entity_data)
            index += 1
        #print(data[address:address+index*0x0C].hex())
        self.data = data[self._address:self._address+index*0x0C]
    
    def updateName(self, list_index:int, fromDict:bool=False): # for convenience
        if fromDict:
            entity_data = self.entityToBytes(self.entityList[list_index])
        else:
            entity_data = self.data[list_index*0x0C:list_index*0x0C+0x0C]
        self._updateNameFromData(list_index, entity_data)

    def _updateNameFromData(self, list_index:int, entity_data: bytes):
        dict_current = self._namedict
        dict_previous = None
        param_list = []
        param_size = 4 # how many levels of dicts there are
        for i in range(1, param_size+1):
            if (not len(param_list) or (len(param_list) and not param_list[i-2].startswith("0x"))) and entity_data[i] in dict_current:
                param_list.append(dict_current[entity_data[i]][0])
            elif dict_previous is not None and None in dict_previous.keys() and entity_data[i] in dict_previous[None][1]: # search for wildcard info
                param_list.append(dict_previous[None][1][entity_data[i]][0])
            else: # no matches found
                param_list.append(f"0x{entity_data[i]:02X}")
            if len(param_list) == param_size: break
            dict_previous = dict_current
            try:
                dict_current = dict_current[entity_data[i]][1] # go to dict nested inside
            except KeyError:
                dict_current = {}

        self.nameList[list_index] = {
            "flag": f"0x{entity_data[0]:02X}", # might be some kind of bitmask: 0x02 for collectibles(?), 0x40 is used sometimes...
            "kind": param_list[0],
            "subkind": param_list[1],
            "role": param_list[2],
            "modifier": param_list[3],
            "unk5": f"0x{entity_data[5]:02X}",
            "unk6": f"0x{entity_data[6]:02X}", # a count for something
            "unk7": f"0x{entity_data[7]:02X}",
            "unk8": f"0x{entity_data[8]:02X}", # 0x00 or 0xFF
            "unk9": f"0x{entity_data[9]:02X}",
            "unkA": f"0x{entity_data[10]:02X}",
            "unkB": f"0x{entity_data[11]:02X}",
        }
    
    def entityToBytes(self, entity:dict[str]):
        data = bytes()
        for key in entity:
            val = entity[key]
            data += int.to_bytes(val, 1, byteorder='little')
        return data

    def toBytes(self):
        data = bytes()
        for entity in self.entityList:
            data += self.entityToBytes(entity)
        return data

# EntityTemplateCoord/SpawnPoint of rmz3 decomp
class EntityCoordinates:
    def __init__(self, data: bytes, address: int):
        self.startOffset = address
        self.endOffset = self.startOffset + data[self.startOffset:].find(bytes.fromhex("FFFFFF7FFF7F0000"))+0x08
        self.data = data[self.startOffset:self.endOffset]
        #self.slotMax = 0
        self.entityList: list[dict] = []
        if self.startOffset == 0: return
        for i in range(self.startOffset, self.endOffset, 0x08):
            self.entityList.append({
                "x": int.from_bytes(data[i:i+4], byteorder='little'),
                "y": int.from_bytes(data[i+4:i+6], byteorder='little'),
                "slot": int.from_bytes(data[i+6:i+8], byteorder='little')})
            #self.slotMax = max(self.slotMax, self.entityList[-1]["slot"])
    
    def toBytes(self):
        data = bytes()
        for entity in self.entityList:
            #data += bytes.fromhex(hex(entity["x"]).removeprefix("0x")+hex(entity["y"]).removeprefix("0x")+hex(entity["slot"]).removeprefix("0x"))
            for key in entity:
                val = entity[key]
                data += int.to_bytes(val, 4 if key=="x" else 2, byteorder='little')
        return data

class Level: # LZ10 compressed
    def __init__(self, data: bytes, compressed: bool=True):
        self.compressed = compressed
        if self.compressed:
            self.data = ndspy.lz10.decompress(data)
        else:
            self.data = data
        self.metaTiles_offset = int.from_bytes(self.data[0x00:0x04], byteorder='little')
        self.collision_offset = int.from_bytes(self.data[0x04:0x08], byteorder='little')
        self.screens_offset = int.from_bytes(self.data[0x08:0x0C], byteorder='little')
        self.metaTiles: list[list[int]] = []
        for i in range(self.metaTiles_offset, self.collision_offset, 8): # 4 tiles in metaTile
            self.metaTiles.append([int.from_bytes(self.data[i:i+0x02], byteorder='little'),
                                   int.from_bytes(self.data[i+0x02:i+0x04], byteorder='little'),
                                   int.from_bytes(self.data[i+0x04:i+0x06], byteorder='little'),
                                   int.from_bytes(self.data[i+0x06:i+0x08], byteorder='little')])
        self.collision: list[list[int]] = []
        for i in range(self.collision_offset, self.screens_offset, 2): # collision shape and attributes
            assert (i-self.collision_offset)//2 < len(self.metaTiles)
            shape = int.from_bytes(self.data[i:i+0x01], byteorder='little')
            attributes = int.from_bytes(self.data[i+0x01:i+0x02], byteorder='little')
            self.collision.append([shape, attributes])
            #if (shape & 0xF0) >> 4 not in [0,1,4,8]: # find tiles with odd attributes
            #    print(f"{shape:02X}", len(self.collision))
        self.screens: list[list[int]] = []
        screenTiles: list[int] = []
        screenTile_index = 0
        for i in range(self.screens_offset, len(self.data), 2):
            screenTiles.append(int.from_bytes(self.data[i:i+0x02], byteorder='little'))
            if screenTile_index>0 and (screenTile_index+1) % (16*12) == 0:
                self.screens.append(screenTiles.copy())
                screenTiles.clear()
            screenTile_index += 1
        #print(len(self.metaTiles),len(self.collision))

    def toBytes(self):
        self.data = bytearray()
        self.data += int.to_bytes(self.metaTiles_offset, 4, 'little')
        self.data += int.to_bytes(self.collision_offset, 4, 'little')
        self.data += int.to_bytes(self.screens_offset, 4, 'little')
        # convert tiles, collision and screens back to bytes
        self.data.extend([byte for metaTile in self.metaTiles for tile in metaTile for byte in [tile & 0xFF, (tile & 0xFF00) >> 8]])
        self.data.extend([byte for metaTile in self.collision for byte in metaTile])
        self.data.extend([byte for screen in self.screens for metaTileId in screen for byte in [metaTileId & 0xFF, (metaTileId & 0xFF00) >> 8]])
        return self.data if not self.compressed else ndspy.lz10.compress(self.data) # compression is not as efficient. Resulting file is bigger

class PaletteSection:
    def __init__(self, data: bytes, compressed: bool):
        if compressed:
            self.data = ndspy.lz10.decompress(data)
        else:
            self.data = data
            
        self.palHeaderCount = int.from_bytes(self.data[0x00:0x04], 'little')
        assert self.palHeaderCount < 0xFF
        self.paletteHeaders: list[PaletteHeader] = []
        self.paletteOffsets = []
        for i in range(self.palHeaderCount):
            self.paletteOffsets.append(int.from_bytes(self.data[0x04+i*0x04:0x08+i*0x04], 'little'))
        for i in range(self.palHeaderCount):
            if i+1 >= self.palHeaderCount:
                data = self.data[self.paletteOffsets[i]:]
            else:
                if self.paletteOffsets[i] == self.paletteOffsets[i+1]:
                    data = self.data[self.paletteOffsets[i]:self.paletteOffsets[i]+0x200]
                else:
                    data = self.data[self.paletteOffsets[i]:self.paletteOffsets[i+1]]
            self.paletteHeaders.append(PaletteHeader(data))
        

    def toBytes(self):
        # convert properties back to bytes
        return ndspy.lz10.compress(self.data)

class PaletteHeader:
    ENTRY_SIZE = 0x0C
    def __init__(self, data: bytes):
        self.data = data
        self.palCount = int.from_bytes(self.data[0x00:0x04], 'little')
        self.palettes: list[int, int] = []
        for i in range(self.palCount):
            self.palettes.append([int.from_bytes(self.data[0x04+i*0x08:i*0x08+0x08], 'little'), # ID
                                  int.from_bytes(self.data[0x08+i*0x08:i*0x08+0x0C], 'little')]) # Pointer
        self.palEnd = [int.from_bytes(self.data[0x04+self.palCount*0x08:self.palCount*0x08+0x08], 'little'),
                       int.from_bytes(self.data[0x08+self.palCount*0x08:self.palCount*0x08+0x0C], 'little')]