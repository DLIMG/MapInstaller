'''
pygetmap:

Download web map by cooridinates

'''

# Longitude 经度
# Latitude   纬度
# Mecator x = y = [-20037508.3427892,20037508.3427892]
# Mecator Latitue = [-85.05112877980659，85.05112877980659]

import sys
import time
from pathlib import Path

from PyQt5.QtWidgets import (QApplication, QMainWindow, QMessageBox,
                             QWidget, QVBoxLayout, QHBoxLayout, QGridLayout,
                             QLabel, QLineEdit, QComboBox, QPushButton,
                             QFrame, QProgressBar, QDialog)
from PyQt5.QtCore import QThread, pyqtSignal, QTimer, Qt, QEvent
from PyQt5.QtWebEngineWidgets import QWebEngineView, QWebEngineSettings
from PyQt5.QtCore import QUrl
from PyQt5.QtGui import QPixmap, QImage, QFont, QPainter, QColor, QIcon

import math
from math import floor, pi, log, tan, atan, exp
from threading import Thread, Lock
import urllib.request as ur
import PIL.Image as pil
import io


MAP_URLS = {
    # "google": "http://mt2.google.cn/vt/lyrs={style}&hl=zh-CN&gl=CN&src=app&x={x}&y={y}&z={z}",
    "google": "https://gac-geo.googlecnapps.cn/maps/vt/lyrs={style}&hl=zh-CN&gl=CN&src=app&x={x}&y={y}&z={z}",
    "amap": "http://wprd02.is.autonavi.com/appmaptile?style={style}&x={x}&y={y}&z={z}",
    "tencent_s": "http://p3.map.gtimg.com/sateTiles/{z}/{fx}/{fy}/{x}_{y}.jpg",
    "tencent_m": "http://rt0.map.gtimg.com/tile?z={z}&x={x}&y={y}&styleid=3",
    "arcgis": "https://services.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}"}

COUNT = 0
mutex = Lock()

BASE_FONT_SIZE = 18
ALIGN_INFO_FONT_SIZE = 19
ALIGN_HINT_FONT_SIZE = 18


def get_app_icon_path():
    """Return the icon path in source and PyInstaller environments."""
    base_path = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
    return str(base_path / "map.ico")


import math
from math import floor, pi, log, tan, atan, exp
def transformLat(x, y):
    ret = -100.0 + 2.0 * x + 3.0 * y + 0.2 * y * y + 0.1 * x * y + 0.2 * math.sqrt(abs(x))
    ret += (20.0 * math.sin(6.0 * x * math.pi) + 20.0 * math.sin(2.0 * x * math.pi)) * 2.0 / 3.0
    ret += (20.0 * math.sin(y * math.pi) + 40.0 * math.sin(y / 3.0 * math.pi)) * 2.0 / 3.0
    ret += (160.0 * math.sin(y / 12.0 * math.pi) + 320 * math.sin(y * math.pi / 30.0)) * 2.0 / 3.0
    return ret


def transformLon(x, y):
    ret = 300.0 + x + 2.0 * y + 0.1 * x * x + 0.1 * x * y + 0.1 * math.sqrt(abs(x))
    ret += (20.0 * math.sin(6.0 * x * math.pi) + 20.0 * math.sin(2.0 * x * math.pi)) * 2.0 / 3.0
    ret += (20.0 * math.sin(x * math.pi) + 40.0 * math.sin(x / 3.0 * math.pi)) * 2.0 / 3.0
    ret += (150.0 * math.sin(x / 12.0 * math.pi) + 300.0 * math.sin(x / 30.0 * math.pi)) * 2.0 / 3.0
    return ret


def delta(lat, lon):
    '''
    Krasovsky 1940
    //
    // a = 6378245.0, 1/f = 298.3
    // b = a * (1 - f)
    // ee = (a^2 - b^2) / a^2;
    '''
    a = 6378245.0  # a: 卫星椭球坐标投影到平面地图坐标系的投影因子。
    ee = 0.00669342162296594323  # ee: 椭球的偏心率。
    dLat = transformLat(lon - 105.0, lat - 35.0)
    dLon = transformLon(lon - 105.0, lat - 35.0)
    radLat = lat / 180.0 * math.pi
    magic = math.sin(radLat)
    magic = 1 - ee * magic * magic
    sqrtMagic = math.sqrt(magic)
    dLat = (dLat * 180.0) / ((a * (1 - ee)) / (magic * sqrtMagic) * math.pi)
    dLon = (dLon * 180.0) / (a / sqrtMagic * math.cos(radLat) * math.pi)
    return {'lat': dLat, 'lon': dLon}


def outOfChina(lat, lon):
    if (lon < 72.004 or lon > 137.8347):
        return True
    if (lat < 0.8293 or lat > 55.8271):
        return True
    return False


def gcj_to_wgs(gcjLon, gcjLat):
    if outOfChina(gcjLat, gcjLon):
        print("??")
        return (gcjLon, gcjLat)
    d = delta(gcjLat, gcjLon)
    return (gcjLon - d["lon"], gcjLat - d["lat"])


def wgs_to_gcj(wgsLon, wgsLat):
    if outOfChina(wgsLat, wgsLon):
        return wgsLon, wgsLat
    d = delta(wgsLat, wgsLon);
    return wgsLon + d["lon"], wgsLat + d["lat"]


# --------------------------------------------------------------

# ------------------wgs84与web墨卡托互转-------------------------

# WGS-84经纬度转Web墨卡托
def wgs_to_macator(x, y):
    y = 85.0511287798 if y > 85.0511287798 else y
    y = -85.0511287798 if y < -85.0511287798 else y

    x2 = x * 20037508.34 / 180
    y2 = log(tan((90 + y) * pi / 360)) / (pi / 180)
    y2 = y2 * 20037508.34 / 180
    return x2, y2


# Web墨卡托转经纬度
def mecator_to_wgs(x, y):
    x2 = x / 20037508.34 * 180
    y2 = y / 20037508.34 * 180
    y2 = 180 / pi * (2 * atan(exp(y2 * pi / 180)) - pi / 2)
    return x2, y2


# -------------------------------------------------------------

# ---------------------------------------------------------
'''
东经为正，西经为负。北纬为正，南纬为负
j经度 w纬度 z缩放比例[0-22] ,对于卫星图并不能取到最大，测试值是20最大，再大会返回404.
山区卫星图可取的z更小，不同地图来源设置不同。
'''


# 根据WGS-84 的经纬度获取谷歌地图中的瓦片坐标
def wgs84_to_tile(j, w, z):
    '''
    Get google-style tile cooridinate from geographical coordinate
    j : Longittude
    w : Latitude
    z : zoom
    '''
    isnum = lambda x: isinstance(x, int) or isinstance(x, float)
    if not (isnum(j) and isnum(w)):
        raise TypeError("j and w must be int or float!")

    if not isinstance(z, int) or z < 0 or z > 22:
        raise TypeError("z must be int and between 0 to 22.")

    if j < 0:
        j = 180 + j
    else:
        j += 180
    j /= 360  # make j to (0,1)

    w = 85.0511287798 if w > 85.0511287798 else w
    w = -85.0511287798 if w < -85.0511287798 else w
    w = log(tan((90 + w) * pi / 360)) / (pi / 180)
    w /= 180  # make w to (-1,1)
    w = 1 - (w + 1) / 2  # make w to (0,1) and left top is 0-point

    num = 2 ** z
    x = floor(j * num)
    y = floor(w * num)
    return x, y


def tileframe_to_mecatorframe(zb):
    # 根据瓦片四角坐标，获得该区域四个角的web墨卡托投影坐标
    inx, iny = zb["LT"]  # left top
    inx2, iny2 = zb["RB"]  # right bottom
    length = 20037508.3427892
    sum = 2 ** zb["z"]
    LTx = inx / sum * length * 2 - length
    LTy = -(iny / sum * length * 2) + length

    RBx = (inx2 + 1) / sum * length * 2 - length
    RBy = -((iny2 + 1) / sum * length * 2) + length

    # LT=left top,RB=right buttom
    # 返回四个角的投影坐标
    res = {'LT': (LTx, LTy), 'RB': (RBx, RBy),
           'LB': (LTx, RBy), 'RT': (RBx, LTy)}
    return res


def tileframe_to_pixframe(zb):
    # 瓦片坐标转化为最终图片的四个角像素的坐标
    out = {}
    width = (zb["RT"][0] - zb["LT"][0] + 1) * 256
    height = (zb["LB"][1] - zb["LT"][1] + 1) * 256
    out["LT"] = (0, 0)
    out["RT"] = (width, 0)
    out["LB"] = (0, -height)
    out["RB"] = (width, -height)
    return out


# -----------------------------------------------------------


class Downloader(Thread):
    # multiple threads downloader
    def __init__(self, index, count, urls, datas, update):
        # index 表示第几个线程，count 表示线程的总数，urls 代表需要下载url列表，datas代表要返回的数据列表。
        # update 表示每下载一个成功就进行的回调函数。
        super().__init__()
        self.urls = urls
        self.datas = datas
        self.index = index
        self.count = count
        self.update = update

    def download(self, url):
        HEADERS = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Accept': 'image/webp,image/*,*/*;q=0.8',
            'Accept-Language': 'zh-CN,zh;q=0.9',
        }
        for attempt in range(5):
            try:
                req = ur.Request(url, headers=HEADERS)
                resp = ur.urlopen(req, timeout=15)
                return resp.read()
            except Exception:
                import time as _t
                _t.sleep(1.0 + attempt * 1.5)
        raise Exception(f"Download failed after 5 retries")

    def run(self):
        for i, url in enumerate(self.urls):
            if i % self.count != self.index:
                continue
            self.datas[i] = self.download(url)
            if mutex.acquire():
                self.update()
                mutex.release()


def geturl(source, x, y, z, style):
    '''
    Get the picture's url for download.
    style:
        m for map
        s for satellite
    source:
        google or amap or tencent
    x y:
        google-style tile coordinate system
    z:
        zoom
    '''
    if source == 'google':
        furl = MAP_URLS["google"].format(x=x, y=y, z=z, style=style)
    elif source == 'arcgis':
        furl = MAP_URLS["arcgis"].format(x=x, y=y, z=z, style=style)
    elif source == 'amap':
        if style == 's':
            style = 6
        elif style == 'm':
            style = 7
        else:
            style = int(style)
        furl = MAP_URLS["amap"].format(x=x, y=y, z=z, style=style)
    elif source == 'tencent':
        y = 2 ** z - 1 - y
        if style == 's':
            furl = MAP_URLS["tencent_s"].format(
                x=x, y=y, z=z, fx=floor(x / 16), fy=floor(y / 16))
        else:
            furl = MAP_URLS["tencent_m"].format(x=x, y=y, z=z)
    else:
        raise Exception("Unknown Map Source ! ")

    return furl


def downpics(urls, multi=1, progress_cb=None):
    def makeupdate(s):
        def up():
            global COUNT
            COUNT += 1
            print("\b" * 45, end='')
            print("DownLoading ... [{0}/{1}]".format(COUNT, s), end='')
            if progress_cb:
                progress_cb(COUNT, s)
        return up

    url_len = len(urls)
    datas = [None] * url_len
    global COUNT
    COUNT = 0
    if progress_cb:
        progress_cb(0, url_len)
    if multi < 1 or multi > 20 or not isinstance(multi, int):
        raise Exception("multi of Downloader shuold be int and between 1 to 20.")
    tasks = [Downloader(i, multi, urls, datas, makeupdate(url_len)) for i in range(multi)]
    for i in tasks:
        i.start()
    for i in tasks:
        i.join()

    return datas


def getpic(x1, y1, x2, y2, z, source='google', outfile="MAP_OUT.png", style='s',
           progress_cb=None, label_style=None, return_img=False, tile_margin=0):
    pos1x, pos1y = wgs84_to_tile(x1, y1, z)
    pos2x, pos2y = wgs84_to_tile(x2, y2, z)
    if tile_margin:
        max_tile = 2 ** z - 1
        pos1x = max(0, pos1x - tile_margin)
        pos1y = max(0, pos1y - tile_margin)
        pos2x = min(max_tile, pos2x + tile_margin)
        pos2y = min(max_tile, pos2y + tile_margin)

    lenx = pos2x - pos1x + 1
    leny = pos2y - pos1y + 1
    print("Total number：{x} X {y}".format(x=lenx, y=leny))

    urls = [geturl(source, i, j, z, style) for j in range(pos1y, pos1y + leny) for i in range(pos1x, pos1x + lenx)]

    datas = downpics(urls, progress_cb=progress_cb)

    print("\nDownload Finished！ Pics Mergeing......")
    outpic = pil.new('RGBA', (lenx * 256, leny * 256))
    for i, data in enumerate(datas):
        try:
            picio = io.BytesIO(data)
            small_pic = pil.open(picio)
        except Exception:
            small_pic = pil.new('RGBA', (256, 256), (0, 0, 0, 0))
        y, x = i // lenx, i % lenx
        outpic.paste(small_pic, (x * 256, y * 256))

    if label_style is not None:
        print('Downloading label overlay...')
        label_urls = [geturl(source, i, j, z, label_style) for j in range(pos1y, pos1y + leny) for i in range(pos1x, pos1x + lenx)]
        label_datas = downpics(label_urls, progress_cb=progress_cb)
        print('Overlaying labels...')
        for i, data in enumerate(label_datas):
            try:
                picio = io.BytesIO(data)
                lbl = pil.open(picio).convert('RGBA')
            except Exception:
                lbl = pil.new('RGBA', (256, 256), (0, 0, 0, 0))
            y, x = i // lenx, i % lenx
            outpic.paste(lbl, (x * 256, y * 256), lbl)

    print('Pics Merged！ Exporting......')
    if return_img:
        return outpic
    outpic.save(outfile)
    print('Exported to file！')
    return {"LT": (pos1x, pos1y), "RT": (pos2x, pos1y), "LB": (pos1x, pos2y), "RB": (pos2x, pos2y), "z": z}


def screen_out(zb, name):
    if not zb:
        print("N/A")
        return
    print("坐标形式：", name)
    print("左上：({0:.5f},{1:.5f})".format(*zb['LT']))
    print("右上：({0:.5f},{1:.5f})".format(*zb['RT']))
    print("左下：({0:.5f},{1:.5f})".format(*zb['LB']))
    print("右下：({0:.5f},{1:.5f})".format(*zb['RB']))


def file_out(zb, file, target="keep", output="file"):
    '''
    zh_in  : tile coordinate
    file   : a text file for ArcGis
    target : keep = tile to Geographic coordinate
             gcj  = tile to Geographic coordinate,then wgs84 to gcj
             wgs  = tile to Geographic coordinate,then gcj02 to wgs84
    '''
    pixframe = tileframe_to_pixframe(zb)
    Xframe = tileframe_to_mecatorframe(zb)
    for i in ["LT", "LB", "RT", "RB"]:
        Xframe[i] = mecator_to_wgs(*Xframe[i])
    if target == "keep":
        pass;
    elif target == "gcj":
        for i in ["LT", "LB", "RT", "RB"]:
            Xframe[i] = wgs_to_gcj(*Xframe[i])
    elif target == "wgs":
        for i in ["LT", "LB", "RT", "RB"]:
            Xframe[i] = gcj_to_wgs(*Xframe[i])
    else:
        raise Exception("Invalid argument: target.")

    if output == "file":
        f = open(file, "w")
        # for i in ["LT", "LB", "RT", "RB"]:
        #     f.write("{0[0]:.5f}, {0[1].5f}, {1[0].5f}, {1[1].5f}\n".format(pixframe[i], Xframe[i]))
        f.close()
        print("Exported link file to ", file)
    else:
        screen_out(Xframe, target)

class Worker(QThread):
    finished_signal = pyqtSignal()
    progress_signal = pyqtSignal(int, int)

    def __init__(self, parent=None):
        super(Worker, self).__init__(parent)
        self.topy = 0
        self.topx = 0
        self.undery = 0
        self.underx = 0
        self.nlevel = 0
        self.source = "google"
        self.style = "y"
        self.outfile = "output.png"
        self.label_style = None
        self.label_img = None
        self.align_mode = False

    def run(self):
        def on_progress(cur, total):
            self.progress_signal.emit(cur, total)

        if self.align_mode:
            self._sat_img = getpic(self.topy, self.topx, self.undery, self.underx,
                                    self.nlevel + 10, source=self.source, style=self.style,
                                    progress_cb=on_progress, return_img=True)
            self._lbl_img = getpic(self._lbl_x, self._lbl_y, self._lbl_x2, self._lbl_y2,
                                    self.nlevel + 10, source='amap', style='8',
                                    progress_cb=on_progress, return_img=True,
                                    tile_margin=1)
            self._lbl_offset = calculate_center_offset(
                self._lbl_img.size, self._sat_img.size
            )
        else:
            getpic(self.topy, self.topx, self.undery, self.underx,
                   self.nlevel + 10, source=self.source, style=self.style,
                   outfile=self.outfile, progress_cb=on_progress,
                   label_style=self.label_style)
        self.finished_signal.emit()


def calculate_fit_scale(image_width, image_height, area_width, area_height):
    """Return the largest scale that keeps the whole image inside the area."""
    if min(image_width, image_height, area_width, area_height) <= 0:
        return 0
    return min(area_width / image_width, area_height / image_height)


def calculate_center_offset(layer_size, canvas_size):
    """Center a layer over a canvas without resizing either image."""
    layer_width, layer_height = layer_size
    canvas_width, canvas_height = canvas_size
    return (
        (canvas_width - layer_width) // 2,
        (canvas_height - layer_height) // 2,
    )


class LabelAlignDialog(QDialog):
    """Manual label alignment with zoom (wheel), pan (drag), nudge (arrows)."""

    def __init__(self, sat_img, lbl_img, outfile, parent=None,
                 initial_offset=(0, 0)):
        super().__init__(parent)
        self.sat_img = sat_img
        self.lbl_img = lbl_img
        self.outfile = outfile
        self.dx, self.dy = initial_offset
        self.zoom = 0
        self._auto_fit = True
        self.pan_x = 0
        self.pan_y = 0
        self._dragging = False
        self._drag_start = (0, 0)
        self._pan_start = (0, 0)
        self._composite_cache = None
        self._composite_cache_key = None
        self._scaled_cache = None
        self._scaled_cache_key = None
        self._quality_timer = QTimer(self)
        self._quality_timer.setSingleShot(True)
        self._quality_timer.setInterval(140)
        self._quality_timer.timeout.connect(self._render_high_quality)

        self.setWindowTitle("标注对齐 — 滚轮缩放 | 拖拽平移 | 方向键微调 | 回车保存")
        self.setFocusPolicy(Qt.StrongFocus)
        self.setMouseTracking(True)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        toolbar = QWidget(objectName="alignmentToolbar")
        toolbar.setMinimumHeight(62)
        toolbar.setStyleSheet("background:#f0f2f5; border-bottom:1px solid #dadce0;")
        tl = QHBoxLayout(toolbar)
        tl.setContentsMargins(12, 4, 12, 4)

        self.info_label = QLabel(f"偏移 X={self.dx}  Y={self.dy}  |  zoom={self.zoom:.0%}")
        self.info_label.setStyleSheet(
            f"font-size:{ALIGN_INFO_FONT_SIZE}px; font-weight:bold; color:#202124;"
        )
        tl.addWidget(self.info_label)
        tl.addStretch()

        hint = QLabel("🖱 滚轮缩放 | 拖拽平移 | ←↑↓→微调 | PgUp/PgDn快移 | 回车保存 | Esc取消")
        hint.setObjectName("alignmentHint")
        hint.setStyleSheet(
            f"font-size:{ALIGN_HINT_FONT_SIZE}px; font-weight:bold; color:#30343b;"
            " background:#fff4ce; border:1px solid #e6b800; border-radius:6px;"
            " padding:7px 12px;"
        )
        tl.addWidget(hint)
        layout.addWidget(toolbar)

        self.img_label = QLabel()
        self.img_label.setAlignment(Qt.AlignCenter)
        self.img_label.setStyleSheet("background:#e8eaed;")
        self.img_label.installEventFilter(self)
        layout.addWidget(self.img_label, 1)

    def showEvent(self, event):
        super().showEvent(event)
        QTimer.singleShot(0, self._render)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self.zoom > 0:
            self._render(fast=True)
            self._quality_timer.start()

    def _composited_pixmap(self):
        key = (self.dx, self.dy)
        if self._composite_cache_key != key:
            result = self.sat_img.convert("RGBA")
            label = self.lbl_img.convert("RGBA")
            result.paste(label, (self.dx, self.dy), label)
            w, h = result.size
            data = result.tobytes("raw", "RGBA")
            qimg = QImage(data, w, h, QImage.Format_RGBA8888).copy()
            self._composite_cache = QPixmap.fromImage(qimg)
            self._composite_cache_key = key
            self._scaled_cache = None
            self._scaled_cache_key = None
        return self._composite_cache

    def _render(self, fast=None):
        w, h = self.sat_img.size
        cw = self.img_label.width()
        ch = self.img_label.height()
        if min(cw, ch, w, h) <= 0:
            return

        if self._auto_fit:
            self.zoom = calculate_fit_scale(w, h, cw, ch)

        nw = max(1, int(w * self.zoom))
        nh = max(1, int(h * self.zoom))
        source = self._composited_pixmap()
        core_key = (self._composite_cache_key, nw, nh)
        reuse_current_quality = (
            fast is None
            and self._scaled_cache_key is not None
            and self._scaled_cache_key[:3] == core_key
        )
        quality = Qt.FastTransformation if fast else Qt.SmoothTransformation
        scale_key = core_key + (quality,)
        if not reuse_current_quality and self._scaled_cache_key != scale_key:
            self._scaled_cache = source.scaled(
                nw, nh, Qt.IgnoreAspectRatio, quality
            )
            self._scaled_cache_key = scale_key

        ox = (cw - nw) // 2 + self.pan_x
        oy = (ch - nh) // 2 + self.pan_y
        canvas = QPixmap(cw, ch)
        canvas.fill(QColor(220, 220, 225))
        painter = QPainter(canvas)
        painter.drawPixmap(ox, oy, self._scaled_cache)
        painter.end()
        self.img_label.setPixmap(canvas)
        self.info_label.setText(
            f"偏移 X={self.dx}  Y={self.dy}  |  zoom={self.zoom:.0%}"
            f"  |  图像 {w}×{h}"
        )

    def _render_high_quality(self):
        self._render(fast=False)

    def _render_legacy(self):
        result = self.sat_img.copy()
        lbl = self.lbl_img.copy()
        result.paste(lbl, (self.dx, self.dy), lbl)

        w, h = result.size
        cw = self.img_label.width()
        ch = self.img_label.height()
        if cw <= 0 or w <= 0:
            return

        if self._auto_fit:
            self.zoom = calculate_fit_scale(w, h, cw, ch)

        nw = max(1, int(w * self.zoom))
        nh = max(1, int(h * self.zoom))
        scaled = result.resize((nw, nh), pil.LANCZOS)

        ox = (cw - nw) // 2 + self.pan_x
        oy = (ch - nh) // 2 + self.pan_y

        canvas = pil.new('RGBA', (cw, ch), (220, 220, 225, 255))
        canvas.paste(scaled, (ox, oy))
        data = canvas.tobytes("raw", "RGBA")
        qimg = QImage(data, cw, ch, QImage.Format_RGBA8888)
        self.img_label.setPixmap(QPixmap.fromImage(qimg))
        self.info_label.setText(
            f"偏移 X={self.dx}  Y={self.dy}  |  zoom={self.zoom:.0%}  |  图像 {w}×{h}"
        )
        self.info_label.setText(
            f"偏移 X={self.dx}  Y={self.dy}  |  zoom={self.zoom:.0%}  |  图像 {w}×{h}"
        )

    def wheelEvent(self, event):
        self._auto_fit = False
        d = event.angleDelta().y()
        if d > 0:
            self.zoom = min(4.0, self.zoom * 1.15)
        else:
            self.zoom = max(0.05, self.zoom / 1.15)
        self._render(fast=True)
        self._quality_timer.start()

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._dragging = True
            self._drag_start = (event.x(), event.y())
            self._pan_start = (self.pan_x, self.pan_y)

    def mouseMoveEvent(self, event):
        if self._dragging:
            dx = event.x() - self._drag_start[0]
            dy = event.y() - self._drag_start[1]
            self.pan_x = self._pan_start[0] + dx
            self.pan_y = self._pan_start[1] + dy
            self._render()

    def mouseReleaseEvent(self, event):
        self._dragging = False

    def eventFilter(self, obj, event):
        t = event.type()
        if t == QEvent.KeyPress:
            self.keyPressEvent(event)
            return True
        if t == QEvent.MouseButtonPress:
            self.mousePressEvent(event)
            return True
        if t == QEvent.MouseMove:
            self.mouseMoveEvent(event)
            return True
        if t == QEvent.MouseButtonRelease:
            self.mouseReleaseEvent(event)
            return True
        if t == QEvent.Wheel:
            self.wheelEvent(event)
            return True
        return super().eventFilter(obj, event)

    def keyPressEvent(self, event):
        step = 10 if event.modifiers() & Qt.ShiftModifier else 1
        k = event.key()
        if k == Qt.Key_Left: self.dx -= step
        elif k == Qt.Key_Right: self.dx += step
        elif k == Qt.Key_Up: self.dy -= step
        elif k == Qt.Key_Down: self.dy += step
        elif k == Qt.Key_PageUp: self.dy -= 10
        elif k == Qt.Key_PageDown: self.dy += 10
        elif k == Qt.Key_Home: self.dx -= 10
        elif k == Qt.Key_End: self.dx += 10
        elif k in (Qt.Key_Return, Qt.Key_Enter): self._save(); return
        elif k == Qt.Key_Escape: self.reject(); return
        elif k == Qt.Key_0:
            self._auto_fit = False
            self.zoom = 1.0
            self.pan_x = self.pan_y = 0
        elif k == Qt.Key_Equal or k == Qt.Key_Plus:
            self._auto_fit = False
            self.zoom = min(4.0, self.zoom * 1.2)
        elif k == Qt.Key_Minus:
            self._auto_fit = False
            self.zoom = max(0.05, self.zoom / 1.2)
        else: super().keyPressEvent(event); return
        self._render()

    def _save(self):
        result = self.sat_img.copy()
        lbl = self.lbl_img.copy()
        result.paste(lbl, (self.dx, self.dy), lbl)
        result.save(self.outfile)
        QMessageBox.information(self, "提示", f"已保存: {self.outfile}")
        self.accept()


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("卫星地图下载工具")
        self.resize(1280, 860)
        self.setMinimumSize(1024, 700)

        # ---- central container ----
        central = QWidget(objectName="central")
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # ---- header bar ----
        header = QFrame(objectName="header")
        header.setFixedHeight(68)
        hlay = QHBoxLayout(header)
        hlay.setContentsMargins(24, 0, 24, 0)
        logo = QLabel("  🛰 卫星地图下载工具")
        logo.setObjectName("logo")
        hlay.addWidget(logo)
        hlay.addStretch()
        ver = QLabel("v3.0")
        ver.setObjectName("version")
        hlay.addWidget(ver)
        root.addWidget(header)

        # ---- body ----
        body = QHBoxLayout()
        body.setContentsMargins(20, 16, 20, 20)
        body.setSpacing(16)

        # -- left panel (controls) --
        left = QFrame(objectName="panel")
        left.setFixedWidth(400)
        left_layout = QVBoxLayout(left)
        left_layout.setContentsMargins(24, 22, 24, 22)
        left_layout.setSpacing(16)

        # title
        title = QLabel("导出设置")
        title.setObjectName("panelTitle")
        left_layout.addWidget(title)

        # coord section
        sec1 = QLabel("坐标范围")
        sec1.setObjectName("sectionLabel")
        left_layout.addWidget(sec1)

        grid = QGridLayout()
        grid.setVerticalSpacing(10)
        grid.setHorizontalSpacing(8)

        grid.addWidget(QLabel("左上角"), 0, 0)
        self.top = QLineEdit()
        self.top.setPlaceholderText("例: 30.52, 114.32")
        self.top.setToolTip("输入格式：纬度, 经度（用逗号分隔）")
        grid.addWidget(self.top, 0, 1)
        self.btn_pick_top = QPushButton("📍")
        self.btn_pick_top.setObjectName("btnPick")
        self.btn_pick_top.setToolTip("点击后在地图上选点")
        self.btn_pick_top.clicked.connect(self._start_pick_top)
        grid.addWidget(self.btn_pick_top, 0, 2)

        grid.addWidget(QLabel("右下角"), 1, 0)
        self.under = QLineEdit()
        self.under.setPlaceholderText("例: 30.45, 114.42")
        self.under.setToolTip("输入格式：纬度, 经度（用逗号分隔）")
        grid.addWidget(self.under, 1, 1)
        self.btn_pick_under = QPushButton("📍")
        self.btn_pick_under.setObjectName("btnPick")
        self.btn_pick_under.setToolTip("点击后在地图上选点")
        self.btn_pick_under.clicked.connect(self._start_pick_under)
        grid.addWidget(self.btn_pick_under, 1, 2)
        left_layout.addLayout(grid)

        # options row
        opt_row = QHBoxLayout()
        opt_row.setSpacing(10)

        zoom_box = QVBoxLayout()
        zoom_box.setSpacing(4)
        zoom_box.addWidget(QLabel("清晰度等级"))
        self.level = QComboBox()
        self.level.addItems([str(i) for i in range(10, 21)])
        self.level.setCurrentIndex(8)  # 18
        zoom_box.addWidget(self.level)
        opt_row.addLayout(zoom_box)

        type_box = QVBoxLayout()
        type_box.setSpacing(4)
        type_box.addWidget(QLabel("地图类型"))
        self.type = QComboBox()
        self.type.addItems(["ArcGIS + 手动标注", "ArcGIS卫星", "高德卫星(带标注)", "高德行政地图"])
        self.type.currentIndexChanged.connect(self._on_type_changed)
        type_box.addWidget(self.type)
        opt_row.addLayout(type_box)
        left_layout.addLayout(opt_row)

        # export name
        name_sec = QLabel("导出名称")
        name_sec.setObjectName("sectionLabel")
        left_layout.addWidget(name_sec)
        name_row = QHBoxLayout()
        name_row.setSpacing(10)
        self.mapname = QLineEdit()
        self.mapname.setPlaceholderText("不填则默认 output.png")
        self.mapname.setToolTip("导出的图片文件名，无需加 .png 后缀")
        name_row.addWidget(self.mapname)
        left_layout.addLayout(name_row)

        left_layout.addSpacing(8)

        # action buttons
        self.btn_pick = QPushButton("  📍 坐标拾取")
        self.btn_pick.setObjectName("btnOutline")
        self.btn_pick.clicked.connect(self.openweb1)
        left_layout.addWidget(self.btn_pick)

        self.btn_earth = QPushButton("  🌐 地球模式")
        self.btn_earth.setObjectName("btnOutline")
        self.btn_earth.clicked.connect(self.openweb2)
        left_layout.addWidget(self.btn_earth)

        left_layout.addSpacing(4)

        self.btn_export = QPushButton("  ⬇ 导出地图")
        self.btn_export.setObjectName("btnPrimary")
        self.btn_export.clicked.connect(self.run)
        left_layout.addWidget(self.btn_export)

        # progress bar
        self.progress = QProgressBar()
        self.progress.setObjectName("progressBar")
        self.progress.setVisible(False)
        self.progress.setTextVisible(True)
        left_layout.addWidget(self.progress)

        self.eta_label = QLabel("")
        self.eta_label.setObjectName("etaLabel")
        self.eta_label.setVisible(False)
        left_layout.addWidget(self.eta_label)

        # status bar
        self.status = QLabel("就绪")
        self.status.setObjectName("statusLabel")
        left_layout.addWidget(self.status)

        left_layout.addStretch()

        # step guide
        guide = QFrame(objectName="guideFrame")
        guide_layout = QVBoxLayout(guide)
        guide_layout.setContentsMargins(0, 0, 0, 0)
        guide_layout.setSpacing(6)
        guide_title = QLabel("📋 操作步骤")
        guide_title.setObjectName("guideTitle")
        guide_layout.addWidget(guide_title)
        steps = [
            "① 输入地点 → 浏览找到大致位置",
            "② 点击 📍 按钮 → 在地图上取点",
            "③ 选择地图类型与清晰度",
            "④ 设置导出名称（可不填）",
            "⑤ 点击「⬇ 导出地图」",
        ]
        for s in steps:
            sl = QLabel(s)
            sl.setObjectName("guideStep")
            guide_layout.addWidget(sl)
        left_layout.addWidget(guide)

        body.addWidget(left)

        # -- right panel (map) --
        right = QFrame(objectName="mapPanel")
        right_layout = QVBoxLayout(right)
        right_layout.setContentsMargins(0, 0, 0, 0)
        self.web_view = QWebEngineView()
        self.web_view.settings().setAttribute(QWebEngineSettings.ShowScrollBars, False)
        self.web_view.loadFinished.connect(self._inject_picker_js)

        self.web_view.load(QUrl("https://lbs.qq.com/getPoint/"))

        self._pick_target = None
        self._poll_timer = QTimer()
        self._poll_timer.timeout.connect(self._poll_coords)
        right_layout.addWidget(self.web_view)
        body.addWidget(right, 1)

        root.addLayout(body, 1)

        # ---- worker thread ----
        self.runthread = Worker()
        self.runthread.finished_signal.connect(self.display)
        self.runthread.progress_signal.connect(self._on_progress)

        self.applyStyleSheet()
        self.showMaximized()

    def applyStyleSheet(self):
        self.setStyleSheet("""
            QMainWindow {
                background: #f0f2f5;
            }
            QWidget#central {
                background: #f0f2f5;
            }

            /* ---- header ---- */
            QFrame#header {
                background: #ffffff;
                border-bottom: 1px solid #e0e4e8;
            }
            QLabel#logo {
                font-size: 22px;
                font-weight: bold;
                color: #1a73e8;
            }

            /* ---- panels ---- */
            QFrame#panel {
                background: #ffffff;
                border-radius: 12px;
                border: 1px solid #e8eaed;
            }
            QFrame#mapPanel {
                background: #ffffff;
                border-radius: 4px;
            }
            QLabel#panelTitle {
                font-size: 24px;
                font-weight: bold;
                color: #202124;
                padding-bottom: 6px;
            }
            QLabel#sectionLabel {
                font-size: 17px;
                font-weight: bold;
                color: #5f6368;
                text-transform: uppercase;
                letter-spacing: 0.5px;
                padding-top: 6px;
            }
            QLabel#statusLabel {
                font-size: 19px;
                font-weight: bold;
                color: #202124;
                background: #e8f0fe;
                border: 1px solid #a8c7fa;
                border-radius: 8px;
                padding: 10px 14px;
            }

            /* ---- generic label ---- */
            QLabel {
                color: #3c4043;
                font-size: 18px;
            }

            /* ---- inputs ---- */
            QLineEdit {
                background: #f8f9fa;
                border: 1px solid #dadce0;
                border-radius: 8px;
                padding: 10px 12px;
                color: #202124;
                font-size: 18px;
                min-height: 30px;
            }
            QLineEdit:focus {
                border: 2px solid #1a73e8;
                background: #ffffff;
                padding: 9px 11px;
            }
            QLineEdit::placeholder {
                color: #9aa0a6;
                font-size: 17px;
            }

            /* ---- combobox ---- */
            QComboBox {
                background: #f8f9fa;
                border: 1px solid #dadce0;
                border-radius: 8px;
                padding: 10px 12px;
                color: #202124;
                font-size: 18px;
                min-height: 30px;
            }
            QComboBox:hover {
                border: 1px solid #1a73e8;
            }
            QComboBox::drop-down {
                border: none;
                width: 28px;
            }
            QComboBox QAbstractItemView {
                background: #ffffff;
                border: 1px solid #dadce0;
                border-radius: 4px;
                selection-background-color: #e8f0fe;
                selection-color: #1a73e8;
                color: #202124;
                outline: none;
            }

            /* ---- primary button ---- */
            QPushButton#btnPrimary {
                background: #1a73e8;
                color: #ffffff;
                border: none;
                border-radius: 8px;
                padding: 12px 0;
                font-size: 19px;
                font-weight: bold;
                min-height: 30px;
            }
            QPushButton#btnPrimary:hover {
                background: #1765cc;
            }
            QPushButton#btnPrimary:pressed {
                background: #1557b0;
            }
            QPushButton#btnPrimary:disabled {
                background: #c4cedc;
                color: #ffffff;
            }

            /* ---- outline button ---- */
            QPushButton#btnOutline {
                background: #ffffff;
                color: #3c4043;
                border: 1px solid #dadce0;
                border-radius: 8px;
                padding: 11px 0;
                font-size: 18px;
                font-weight: 500;
                min-height: 28px;
            }
            QPushButton#btnOutline:hover {
                background: #f8f9fa;
                border: 1px solid #1a73e8;
                color: #1a73e8;
            }
            QPushButton#btnOutline:pressed {
                background: #e8eaed;
            }

            /* ---- pick button ---- */
            QPushButton#btnPick {
                background: transparent;
                border: 1px solid #dadce0;
                border-radius: 6px;
                padding: 4px 8px;
                font-size: 17px;
                min-width: 32px;
            }
            QPushButton#btnPick:hover {
                border: 1px solid #1a73e8;
            }

            /* ---- progress bar ---- */
            QProgressBar {
                background: #e8eaed;
                border: none;
                border-radius: 6px;
                height: 22px;
                text-align: center;
                font-size: 16px;
                font-weight: bold;
                color: #202124;
            }
            QProgressBar::chunk {
                background: #1a73e8;
                border-radius: 6px;
            }

            /* ---- ETA label ---- */
            QLabel#etaLabel {
                font-size: 17px;
                color: #5f6368;
                font-weight: bold;
            }

            /* ---- step guide ---- */
            QFrame#guideFrame {
                background: #f8f9fa;
                border: 1px solid #e8eaed;
                border-radius: 10px;
                padding: 12px;
            }
            QLabel#guideTitle {
                font-size: 18px;
                font-weight: bold;
                color: #202124;
                padding-bottom: 4px;
            }
            QLabel#guideStep {
                font-size: 17px;
                color: #5f6368;
            }

            /* ---- web view ---- */
            QWebEngineView {
                background: #ffffff;
            }
        """)

    def run(self):
        strtop = self.top.text().strip()
        strunder = self.under.text().strip()

        if not strtop or not strunder:
            QMessageBox.warning(self, "提示",
                "请先填入坐标！\n\n"
                "操作方法：\n"
                "① 点击左侧「📍 坐标拾取」打开地图\n"
                "② 点击输入框旁的 📍 按钮\n"
                "③ 在地图上点击即可自动填入坐标\n"
                "④ 填好两个坐标后点「导出地图」")
            return

        try:
            parts_top = [x.strip() for x in strtop.split(',')]
            parts_under = [x.strip() for x in strunder.split(',')]
            if len(parts_top) != 2 or len(parts_under) != 2:
                raise ValueError("格式错误")
            topx = float(parts_top[0])
            topy = float(parts_top[1])
            underx = float(parts_under[0])
            undery = float(parts_under[1])
        except Exception:
            QMessageBox.warning(self, "格式错误",
                "坐标格式不正确！\n\n"
                "正确格式示例：30.52, 114.32\n"
                "请用英文逗号分隔纬度和经度。")
            return

        if not (-90 <= topx <= 90 and -90 <= underx <= 90):
            QMessageBox.warning(self, "范围错误",
                "纬度范围应在 -90 到 90 之间。\n"
                "请检查左上角和右下角的第一个数值。")
            return
        if not (-180 <= topy <= 180 and -180 <= undery <= 180):
            QMessageBox.warning(self, "范围错误",
                "经度范围应在 -180 到 180 之间。\n"
                "请检查左上角和右下角的第二个数值。")
            return

        map_idx = self.type.currentIndex()
        if map_idx >= 2 and (outOfChina(topx, topy) or outOfChina(underx, undery)):
            QMessageBox.warning(self, "范围提示",
                "高德地图仅支持中国境内，\n"
                "境外请切换为 ArcGIS卫星。")

        nlevel = self.level.currentIndex()
        style = 's'
        source = 'arcgis'
        label_style = None
        align_mode = False

        if map_idx == 0:
            topy_wgs, topx_wgs = gcj_to_wgs(topy, topx)
            undery_wgs, underx_wgs = gcj_to_wgs(undery, underx)
            source = 'arcgis'
            style = 's'
            align_mode = True
            self._lbl_x, self._lbl_y = topy, topx
            self._lbl_x2, self._lbl_y2 = undery, underx
            topx, topy = topx_wgs, topy_wgs
            underx, undery = underx_wgs, undery_wgs
        elif map_idx == 1:
            topy, topx = gcj_to_wgs(topy, topx)
            undery, underx = gcj_to_wgs(undery, underx)
            source = 'arcgis'
            style = 's'
        elif map_idx == 2:
            source = 'amap'
            style = '6'
            label_style = '8'
        elif map_idx == 3:
            source = 'amap'
            style = 'm'

        topy, undery = min(topy, undery), max(topy, undery)
        topx, underx = max(topx, underx), min(topx, underx)

        outfile = self.mapname.text().strip() + '.png'
        if not self.mapname.text().strip():
            outfile = 'output.png'

        self.runthread.topy = topy
        self.runthread.topx = topx
        self.runthread.undery = undery
        self.runthread.underx = underx
        self.runthread.nlevel = nlevel
        self.runthread.source = source
        self.runthread.style = style
        self.runthread.label_style = label_style
        self.runthread.align_mode = align_mode
        if align_mode:
            self.runthread._lbl_x = self._lbl_x
            self.runthread._lbl_y = self._lbl_y
            self.runthread._lbl_x2 = self._lbl_x2
            self.runthread._lbl_y2 = self._lbl_y2
        self.runthread.outfile = outfile

        self._start_time = time.time()
        self.progress.setVisible(True)
        self.progress.setValue(0)
        self.eta_label.setVisible(True)
        self.eta_label.setText("预计剩余时间：计算中...")
        self.btn_export.setText("  ⏳ 正在导出...")
        self.btn_export.setEnabled(False)
        self.status.setText("正在下载地图瓦片，请稍候...")

        self.runthread.start()

    def _on_progress(self, cur, total):
        elapsed = time.time() - self._start_time
        if cur > 0 and elapsed > 0.5:
            rate = cur / elapsed
            remaining = (total - cur) / rate
            if remaining < 60:
                self.eta_label.setText(f"预计剩余：{remaining:.0f} 秒")
            else:
                self.eta_label.setText(f"预计剩余：{remaining/60:.1f} 分钟")
        self.progress.setMaximum(total)
        self.progress.setValue(cur)

    def display(self):
        self.progress.setVisible(False)
        self.eta_label.setVisible(False)
        if self.runthread.align_mode:
            sat = self.runthread._sat_img
            lbl = self.runthread._lbl_img
            outfile = self.runthread.outfile
            self.btn_export.setEnabled(True)
            self.btn_export.setText("  ⬇ 导出地图")
            self.status.setText("就绪")
            dlg = LabelAlignDialog(
                sat, lbl, outfile, self,
                initial_offset=self.runthread._lbl_offset
            )
            dlg.showMaximized()
            dlg.exec_()
        else:
            QMessageBox.information(self, "提示", f"地图导出成功：{self.mapname.text() or 'output'}.png")
            self.btn_export.setEnabled(True)
            self.btn_export.setText("  ⬇ 导出地图")
            self.status.setText("就绪")

    def openweb1(self):
        self.status.setText("点击 📍 按钮后在地图上选点")
        self.web_view.load(QUrl("https://lbs.qq.com/getPoint/"))

    def openweb2(self):
        self.status.setText("地球模式已加载")
        self.web_view.load(QUrl("https://earth.google.com/web"))

    def _on_type_changed(self, idx):
        tips = {
            0: "ArcGIS卫星 + 手动对齐标注（推荐）",
            1: "ArcGIS卫星（全球可用，无中文标注）",
            2: "高德卫星 + 中文标注（国内推荐）",
            3: "高德行政地图",
        }
        self.status.setText(tips.get(idx, ""))

    def _inject_picker_js(self, ok):
        if not ok:
            return
        js = """
        (function(){
            if (window.__pickerInjected) return;
            window.__pickerInjected = true;
            window.__pickedCoords = '';
            window.__pickReady = false;

            function grabCoords() {
                var els = document.querySelectorAll('*');
                for (var i = 0; i < els.length; i++) {
                    var t = els[i].childNodes.length === 1 && els[i].childNodes[0].nodeType === 3
                        ? els[i].textContent.trim() : els[i].innerText;
                    if (!t) continue;
                    var m = t.match(/\\b([0-9]{1,2}\\.[0-9]{2,})\\s*[,，]\\s*(1[0-9]{2}\\.[0-9]{2,})\\b/);
                    if (m) { window.__pickedCoords = m[1] + ',' + m[2]; return true; }
                }
                return false;
            }

            document.addEventListener('click', function(e) {
                if (!window.__pickReady) return;
                setTimeout(function() { grabCoords(); }, 400);
            }, true);
        })();
        """
        self.web_view.page().runJavaScript(js)

    def _start_pick_top(self):
        self._pick_target = 'top'
        self.web_view.page().runJavaScript("window.__pickedCoords = ''; window.__pickReady = true;")
        self._poll_timer.start(500)
        self.btn_pick_top.setStyleSheet("background: #1a73e8; color: white; border-radius: 4px;")
        self.btn_pick_under.setStyleSheet("")
        self.status.setText("请在地图上点击选取左上角坐标...")

    def _start_pick_under(self):
        self._pick_target = 'under'
        self.web_view.page().runJavaScript("window.__pickedCoords = ''; window.__pickReady = true;")
        self._poll_timer.start(500)
        self.btn_pick_under.setStyleSheet("background: #1a73e8; color: white; border-radius: 4px;")
        self.btn_pick_top.setStyleSheet("")
        self.status.setText("请在地图上点击选取右下角坐标...")

    def _poll_coords(self):
        if self._pick_target is None:
            self._poll_timer.stop()
            return
        def callback(result):
            if not result or self._pick_target is None:
                return
            parts = result.split(',')
            if len(parts) != 2:
                return
            lat, lng = parts[0].strip(), parts[1].strip()
            text = f"{lat}, {lng}"
            if self._pick_target == 'top':
                self.top.setText(text)
                self.status.setText(f"左上角已填入: {text}")
            else:
                self.under.setText(text)
                self.status.setText(f"右下角已填入: {text}")
            self._pick_target = None
            self._poll_timer.stop()
            self.btn_pick_top.setStyleSheet("")
            self.btn_pick_under.setStyleSheet("")
            self.web_view.page().runJavaScript("window.__pickReady = false;")

        self.web_view.page().runJavaScript("window.__pickedCoords", callback)

if __name__ == '__main__':
    app = QApplication([])
    app.setWindowIcon(QIcon(get_app_icon_path()))
    app.setFont(QFont("Microsoft YaHei UI", BASE_FONT_SIZE))
    stats = MainWindow()
    stats.show()
    sys.exit(app.exec_())

    # x = getpic(113.315535, 30.321163, 113.443598,30.271021,
    #            18, source='arcgis', style='s', outfile="xunyang_17s.png")
    # file_out(x, "zb17.txt", "wgs")
