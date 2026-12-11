# -*- coding: utf-8 -*-
"""
Kpler AIS historical -> QGIS (3.x)

Run from the QGIS Python console editor (Open Script... -> Run Script).
Pops up an input dialog (values are remembered between runs), downloads the AIS
positions from the Kpler API and adds two in-memory layers (positions + lines)
to a group called "Ais-historical", styled like the exported symbology files.

Only needs the Python that ships with QGIS (no pandas / geopandas / requests).
"""
import base64
import csv
import io
import os
import re
import urllib.error
import urllib.parse
import urllib.request
import zlib
from datetime import datetime, timezone

from qgis.core import (Qgis, QgsApplication, QgsFeature, QgsField, QgsFields,
                       QgsGeometry, QgsPointXY, QgsProject, QgsSettings,
                       QgsTask, QgsVectorLayer)
from qgis.PyQt.QtCore import QDate, QDateTime, Qt, QTime, QVariant
from qgis.PyQt.QtWidgets import (QCheckBox, QDialog, QDialogButtonBox,
                                 QFormLayout, QLabel, QLineEdit, QMessageBox,
                                 QVBoxLayout)
from qgis.PyQt.QtXml import QDomDocument
from qgis.utils import iface

# --------------------------------------------------------------------------
# Settings
# --------------------------------------------------------------------------
API_URL = "https://api.kpler.com/v2/maritime/ais-historical"
API_FIELDS = ("mmsi,vesselName,flag,sog,cog,posDt,imo,"
              "longitude,latitude,vesselType,dwt,grt,length,vesselUid")
GROUP_NAME = "Ais-historical"
POS_LAYER_NAME = "Positions"
LINE_LAYER_NAME = "Lines"
REQUEST_TIMEOUT = 60          # seconds
MAX_VESSELS = 10              # API limit
MAX_RANGE_DAYS = 365          # API limit (1 year)
TIME_FMT = "%Y-%m-%d %H:%M"
SETTINGS_PREFIX = "ais_historical_kpler/"

# Optional: folder containing pos_symbology.qml / line_symbology.qml.
# If set (and the files exist) they are used instead of the embedded copies.
STYLE_DIR = None

# --------------------------------------------------------------------------
# Embedded symbology (zlib + base64 of pos_symbology.qml / line_symbology.qml)
# --------------------------------------------------------------------------
_EMBEDDED_STYLES = {
    "pos_symbology.qml": """
eNrtnF1v2zYUhu/zKzQBRW4sW5RIiSqcAP1aUWBB26W7KIbBoCjK1ipLLiU7TYf+9x1StuXEke01
RtO1jIPYosijV/w45zmtxeEvz18/e/f+zQvr4zirrDd/PP3t1TPrdFLXs8eDwVRy3ufldKBO9pM6
ObVOL99fvntxcXp+MtQtFkJWWVmc2X4f437oXJZ5WU/msrCtqr7OxTNWi3EpM1Gd2ZfX0xhOj6/t
8xPLGkpRJEIK6Sw8i9W1PLOrcmxbUqRQWnBRcZaLM9tBtjWWLJmDpeRC1JMyObNfrgqegUFpW2kp
uZCsqgWYcW1LFCzORSnhAvG1LqmvZ2BsbajRAiL1ey4WIq9UPaVMaWPFWFTNwerQylkscqhkOZbb
J7Y1n2cg5R9KCA18N3aYz2IHhzh2KEbI8WmKEA69NOXhF9vKyystru/e/Flp0Crns1lTidyu1PTW
mV3LubAHHcr6BLShtbIwFSSOEXFC4oEyxgMn5oHrMJaErp+QKOR4UxnpUobWytC2/EOUIdDlrXUF
AQ0DgrmTMIwdjFPoMYapEwuakMQnLnFZqwt195i31uV9nS4PdNG1LibiSHDGHIISDiMZUSfyXeYE
acxiHvvYj4NWl9ety1/rol+ni6pxVJWXyhIaghyCHEFj5uAoQjCIWDici4i7CYtSQVtltFsZbkfS
dQ/TNhxsroZhY6ldG82xlUo2FSMJa0uZti2eZ7NRXY7Ep1oUtZ5CWTViRTZVy09Pdr1oR3LSLFmW
zyZM12uW6pTJDwKWdgF225WpL5mwmo0SkWaFSEYzWcL91Fm7XHWd17Ma/NLS1gWb2Ztn2/MLls+h
wuqiby9rmRXj1VXV33aIbrZsarRX76q3vAJXXoarko5rqcKbNoaDxsTGnQ/23vowZ9dCLh1govsz
L/mHZZfznFXKEy/GF8vunekCOLX0ZeAVaJg4LElDBxMROTEKA4emERaB56W+8L/Y9+hot+PuYYbl
Yk8Xeh7pkVD9eoT0JtXisdtz+yEmbkRdP/IQCWjgRVBGqecTLwIvHAY4dEnQQx3X5Tp+7L4u6lME
rw4LafZJJE+qGQzu7wya7TPWYWYCQfJzWdQsh0XC4Wg0K7Oi3mONSVleVYMn6m3kev1qMf6Kqbwa
m17X6JRpWol9WvxPajxWr52WRlM2G82LrB7pIL/H8MXFbmPK0B4TAeohj/aIr6eOHMeP3b6np0zY
U3EPRYFL4ZPnhhT7qHO6lPM6h6U3OmTauHtsXGVJPTlKn24aPFbX3rC5q4eXfpAp/w/4tc8PJllT
r+O6WvRoqjFvnztQDHa3keyzOEbHKjtH6k9t6oCJ2jXxFsrP853OYTtcHBYq9/vw+4TLu6xvx87b
bXa0aiLFdoMtkZphlu3jUsH+0gBE4cUdOu8M2uNOry/y5CAb3sqCGrDOWN89hDvL780YHdPmAM4Y
aNBYY+Cg4cBvjIXIYOFPj4WIhr0oWmFhE9tDHwWUYIjoPo28UEOh5+EIUUOChgQNCRoSNCRoSNCQ
4I9Dgp4hQUOCGPAOo5soSChyUahCOiF+oEK6QUGDggYFDQoaFDQoaFDwx0NB36CgQUHk9hD1b6Ig
9l0/gCO3H6IwiqghQUOChgQNCRoSNCRoSPAHJEFsSPCnJ8EQ9ZZfHFx/a7Dvowhv/njme4QGFA0o
GlA0oGhA0YDidwOKq6P1syflHODPeRCWNE+gGJakuAdaeiHeCP++5kMV9INIxX/9/8vLT4YWDS0a
WjS0aGjR0KKhxW9Ai9t8ONROE9zEbGMLgEy0vfJn0+iv9eDumpff6olUtNlfD/cPWt4OGZxfdTRN
MrmcD92t3c62FZfgqXc0bQfwTgtqqN/dmnG3LEAk7nKYAFQbz+TfmKTDwXoqraaWYtksBQ+pajV7
U2iKfTtnRZ1tOAyVo0B4kRm/KBPRsnHzZL46c619a5OHVFAx0Z3UStEbA/xaSkheVNoCb2f2I7Wt
wiO11GU2rSXLIHiOPwtZigaodZsZDEbW7NGxMZzDNnRuddPG/W/XGkI6JdmrotHQ1obeuaM3Vttp
lPWNuiou6cC2KlAL31kufGd74f+HJXlgkDgkh7qfn7s9eXbc4nCwsReKLqjE8lLWtFQz4blI2Tyv
V9uTrE/r7U+srACJmU61BrdrXD5ErmxS5WOmytl0lou7s2WCGRceDRySEtfBSeJBtuyFToD8OOIi
gET64bLl6uOcSdEVXwBw9Q5B+3hbfV8HXqsMCumjeyXWR82FY7V1UIfFv6H9IffIM8lzYVLou7SR
XvPbZtDIDz2CFc1sfzpGBl2V4Ev32DlkVH+STPz4GbbJr/9H+fW+yPpdp4vbkLRRqA8hLheJYvZz
dzhoD9SpVLB6LsXTzRpbZSerIP9SlBrzVWqiam4Xngz1PnvnJ/8CxrHvOw==
""",
    "line_symbology.qml": """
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
""",
}


def load_style(name):
    if STYLE_DIR:
        path = os.path.join(STYLE_DIR, name)
        if os.path.isfile(path):
            with open(path, encoding="utf-8") as fh:
                return fh.read()
    return zlib.decompress(base64.b64decode(_EMBEDDED_STYLES[name])).decode("utf-8")


# --------------------------------------------------------------------------
# Value converters
# --------------------------------------------------------------------------
def _float(v):
    if v is None or v == "":
        return None
    try:
        f = float(v)
    except ValueError:
        return None
    return None if f != f else f          # NaN -> NULL


def _int(v):
    if v is None or v == "":
        return None
    try:
        return int(v)
    except ValueError:
        f = _float(v)
        return None if f is None else int(f)


def _str(v):
    return v if v not in (None, "") else None


def parse_dt(s):
    """Parse an API timestamp into a naive UTC python datetime (or None)."""
    if not s:
        return None
    s = s.strip().replace(" ", "T")
    if s.endswith("Z"):
        s = s[:-1]
    try:
        dt = datetime.fromisoformat(s)
    except ValueError:
        try:
            dt = datetime.strptime(s[:19], "%Y-%m-%dT%H:%M:%S")
        except ValueError:
            return None
    if dt.tzinfo is not None:
        dt = dt.astimezone(timezone.utc).replace(tzinfo=None)
    return dt


def to_qdatetime(dt):
    if dt is None:
        return None
    return QDateTime(QDate(dt.year, dt.month, dt.day),
                     QTime(dt.hour, dt.minute, dt.second, dt.microsecond // 1000),
                     Qt.UTC)


# (name, QVariant type, converter) for the position layer; lon/lat become geometry
POINT_FIELDS = [
    ("mmsi", QVariant.LongLong, _int),
    ("vesselName", QVariant.String, _str),
    ("flag", QVariant.String, _str),
    ("sog", QVariant.Double, _float),
    ("cog", QVariant.Double, _float),
    ("posDt", QVariant.DateTime, _str),     # converted separately
    ("imo", QVariant.LongLong, _int),
    ("vesselType", QVariant.String, _str),
    ("dwt", QVariant.Double, _float),
    ("grt", QVariant.Double, _float),
    ("length", QVariant.Double, _float),
    ("vesselUid", QVariant.LongLong, _int),
]
POSDT_IDX = [f[0] for f in POINT_FIELDS].index("posDt")

LINE_FIELDS = [
    ("vesselUid", QVariant.LongLong),
    ("sog", QVariant.Double),
]


def make_qgs_fields(spec):
    fields = QgsFields()
    for item in spec:
        fields.append(QgsField(item[0], item[1]))
    return fields


# --------------------------------------------------------------------------
# Input dialog + validation
# --------------------------------------------------------------------------
def parse_inputs(token, ids_text, start_text, end_text):
    """Validate the form. Returns (ship_ids, start_dt, end_dt) or raises ValueError."""
    if not token.strip():
        raise ValueError("Token is empty.")

    parts = [p for p in re.split(r"[,\s;]+", ids_text.strip()) if p]
    if not parts:
        raise ValueError("Enter at least one ship id.")
    try:
        ship_ids = list(dict.fromkeys(int(p) for p in parts))   # dedupe, keep order
    except ValueError:
        raise ValueError("Ship ids must be integers separated by commas.")
    if len(ship_ids) > MAX_VESSELS:
        raise ValueError("At most {} vessels per request (got {}).".format(MAX_VESSELS, len(ship_ids)))

    try:
        start = datetime.strptime(start_text.strip(), TIME_FMT)
        end = datetime.strptime(end_text.strip(), TIME_FMT)
    except ValueError:
        raise ValueError("Timestamps must look like 2026-09-17 00:00 (YYYY-MM-DD HH:MM, UTC).")
    if end <= start:
        raise ValueError("timestamp_end must be after timestamp_start.")
    if (end - start).days > MAX_RANGE_DAYS:
        raise ValueError("Maximum time range is {} days.".format(MAX_RANGE_DAYS))

    return ship_ids, start, end


class InputDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("AIS historical (Kpler)")
        self.setMinimumWidth(480)
        s = QgsSettings()

        self.token = QLineEdit(s.value(SETTINGS_PREFIX + "token", "", type=str))
        self.token.setEchoMode(QLineEdit.Password)
        self.ship_ids = QLineEdit(s.value(SETTINGS_PREFIX + "ship_ids", "", type=str))
        self.ship_ids.setPlaceholderText("e.g. 5095621, 1234567   (max {})".format(MAX_VESSELS))
        self.downsample = QCheckBox("keep ~1 position / 10 min + significant turn/speed changes")
        self.downsample.setChecked(s.value(SETTINGS_PREFIX + "downsample", False, type=bool))
        self.start = QLineEdit(s.value(SETTINGS_PREFIX + "start", "", type=str))
        self.start.setPlaceholderText("YYYY-MM-DD HH:MM  (UTC)")
        self.end = QLineEdit(s.value(SETTINGS_PREFIX + "end", "", type=str))
        self.end.setPlaceholderText("YYYY-MM-DD HH:MM  (UTC)")

        form = QFormLayout()
        form.addRow("token", self.token)
        form.addRow("ship_ids (comma separated)", self.ship_ids)
        form.addRow("downsample", self.downsample)
        form.addRow("timestamp_start", self.start)
        form.addRow("timestamp_end", self.end)

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)

        layout = QVBoxLayout(self)
        layout.addLayout(form)
        layout.addWidget(QLabel("Max {} vessels and {} days per request.".format(MAX_VESSELS, MAX_RANGE_DAYS)))
        layout.addWidget(buttons)

        self.params = None

    def accept(self):
        try:
            ship_ids, start, end = parse_inputs(
                self.token.text(), self.ship_ids.text(), self.start.text(), self.end.text())
        except ValueError as e:
            QMessageBox.warning(self, "Check your input", str(e))
            return
        s = QgsSettings()
        s.setValue(SETTINGS_PREFIX + "token", self.token.text().strip())
        s.setValue(SETTINGS_PREFIX + "ship_ids", self.ship_ids.text().strip())
        s.setValue(SETTINGS_PREFIX + "downsample", self.downsample.isChecked())
        s.setValue(SETTINGS_PREFIX + "start", self.start.text().strip())
        s.setValue(SETTINGS_PREFIX + "end", self.end.text().strip())
        self.params = dict(token=self.token.text().strip(), ship_ids=ship_ids,
                           start=start, end=end, downsample=self.downsample.isChecked())
        super().accept()


# --------------------------------------------------------------------------
# API request + feature building (runs in a background task)
# --------------------------------------------------------------------------
def request_csv(token, ship_ids, start, end, downsample):
    ids_sql = ", ".join(map(str, ship_ids))
    start_s = start.strftime("%Y-%m-%dT%H:%M:%SZ")
    end_s = end.strftime("%Y-%m-%dT%H:%M:%SZ")
    params = {
        "format": "csv",
        "filter": "posDt BETWEEN '{}' AND '{}' AND vesselUid IN ({})".format(start_s, end_s, ids_sql),
        "downsample": "dynamic" if downsample else "none",
        "sortBy": "posDt ASC",
        "fields": API_FIELDS,
    }
    req = urllib.request.Request(
        API_URL + "?" + urllib.parse.urlencode(params),
        headers={"Authorization": "Basic {}".format(token)},
    )
    try:
        with urllib.request.urlopen(req, timeout=REQUEST_TIMEOUT) as resp:
            return resp.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", errors="replace")[:300]
        raise RuntimeError("HTTP {} {}\n{}".format(e.code, e.reason, body))


def fetch_and_build(task, token, ship_ids, start, end, downsample, point_fields, line_fields):
    text = request_csv(token, ship_ids, start, end, downsample)
    reader = csv.DictReader(io.StringIO(text))
    if not reader.fieldnames or "latitude" not in reader.fieldnames or "longitude" not in reader.fieldnames:
        raise RuntimeError("Unexpected response from the API:\n" + text[:300])
    rows = list(reader)
    n = len(rows)

    point_feats = []
    track = []          # (vessel key, datetime, x, y, sog, vesselUid)
    for i, row in enumerate(rows):
        if i % 20000 == 0:
            if task.isCanceled():
                return None
            task.setProgress(90.0 * i / n)
        x, y = _float(row.get("longitude")), _float(row.get("latitude"))
        if x is None or y is None:
            continue
        dt = parse_dt(row.get("posDt"))
        attrs = [conv(row.get(name)) for name, _t, conv in POINT_FIELDS]
        attrs[POSDT_IDX] = to_qdatetime(dt)

        f = QgsFeature(point_fields)
        f.setGeometry(QgsGeometry.fromPointXY(QgsPointXY(x, y)))
        f.setAttributes(attrs)
        point_feats.append(f)

        uid = _int(row.get("vesselUid"))
        track.append((-1 if uid is None else uid, dt or datetime.min, x, y, _float(row.get("sog")), uid))

    # Lines: previous position -> current position, per vessel, ordered by time
    track.sort(key=lambda t: (t[0], t[1]))
    line_feats = []
    prev, prev_key = None, None
    for key, _dt, x, y, sog, uid in track:
        if prev is not None and key == prev_key:
            f = QgsFeature(line_fields)
            f.setGeometry(QgsGeometry.fromPolylineXY([QgsPointXY(prev[0], prev[1]), QgsPointXY(x, y)]))
            f.setAttributes([uid, sog])
            line_feats.append(f)
        prev, prev_key = (x, y), key

    return {"points": point_feats, "lines": line_feats, "rows": n}


# --------------------------------------------------------------------------
# Layer creation (main thread)
# --------------------------------------------------------------------------
def apply_style(layer, qml):
    doc = QDomDocument()
    doc.setContent(qml)
    res = layer.importNamedStyle(doc)
    ok, msg = res if isinstance(res, tuple) else (bool(res), "")
    if not ok:
        print("Could not apply style to '{}': {}".format(layer.name(), msg))
    return ok


def make_layer(geom_type, name, fields, features, qml):
    layer = QgsVectorLayer("{}?crs=EPSG:4326".format(geom_type), name, "memory")
    dp = layer.dataProvider()
    dp.addAttributes(list(fields))
    layer.updateFields()
    dp.addFeatures(features)
    layer.updateExtents()
    apply_style(layer, qml)
    return layer


def add_to_project(pos_layer, line_layer):
    project = QgsProject.instance()
    root = project.layerTreeRoot()

    # Group always at the very top of the layer tree
    group = root.findGroup(GROUP_NAME)
    if group is None:
        group = root.insertGroup(0, GROUP_NAME)
    elif root.children()[0].name() != GROUP_NAME:
        clone = group.clone()
        root.insertChildNode(0, clone)
        root.removeChildNode(group)
        group = clone

    # Replace the layers from the previous run
    for node in group.findLayers():
        if node.name() in (POS_LAYER_NAME, LINE_LAYER_NAME):
            project.removeMapLayer(node.layerId())

    for layer in (line_layer, pos_layer):          # positions end up on top of the lines
        project.addMapLayer(layer, False)
        group.insertLayer(0, layer)
        layer.triggerRepaint()
        iface.layerTreeView().refreshLayerSymbology(layer.id())


# --------------------------------------------------------------------------
# Main
# --------------------------------------------------------------------------
_TASKS = []     # keep references so the task isn't garbage collected


def run():
    dlg = InputDialog(iface.mainWindow())
    if dlg.exec_() != QDialog.Accepted:
        return
    p = dlg.params

    point_fields = make_qgs_fields(POINT_FIELDS)
    line_fields = make_qgs_fields(LINE_FIELDS)

    def finished(exception, result=None):
        if exception is not None:
            QMessageBox.critical(iface.mainWindow(), "AIS historical", str(exception))
            return
        if result is None:
            iface.messageBar().pushMessage("AIS historical", "Cancelled.", level=Qgis.Info, duration=5)
            return
        if not result["points"]:
            iface.messageBar().pushMessage(
                "AIS historical", "The API returned no positions for this selection.",
                level=Qgis.Warning, duration=10)
            return

        pos_layer = make_layer("Point", POS_LAYER_NAME, point_fields, result["points"],
                               load_style("pos_symbology.qml"))
        line_layer = make_layer("LineString", LINE_LAYER_NAME, line_fields, result["lines"],
                                load_style("line_symbology.qml"))
        add_to_project(pos_layer, line_layer)
        msg = "{} positions and {} line segments added to group '{}'.".format(
            len(result["points"]), len(result["lines"]), GROUP_NAME)
        print(msg)
        iface.messageBar().pushMessage("AIS historical", msg, level=Qgis.Success, duration=10)

    task = QgsTask.fromFunction(
        "AIS historical: downloading positions", fetch_and_build,
        p["token"], p["ship_ids"], p["start"], p["end"], p["downsample"],
        point_fields, line_fields, on_finished=finished)
    _TASKS.append(task)
    QgsApplication.taskManager().addTask(task)
    iface.messageBar().pushMessage("AIS historical", "Request sent, downloading in the background...",
                                   level=Qgis.Info, duration=5)


run()