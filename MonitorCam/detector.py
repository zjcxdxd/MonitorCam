"""YOLO 检测器（OpenCV DNN 本地推理）与移动侦测。"""
import threading

import cv2
import numpy as np

COCO_CLASSES = [
    "person", "bicycle", "car", "motorcycle", "airplane", "bus", "train",
    "truck", "boat", "traffic light", "fire hydrant", "stop sign",
    "parking meter", "bench", "bird", "cat", "dog", "horse", "sheep", "cow",
    "elephant", "bear", "zebra", "giraffe", "backpack", "umbrella", "handbag",
    "tie", "suitcase", "frisbee", "skis", "snowboard", "sports ball", "kite",
    "baseball bat", "baseball glove", "skateboard", "surfboard",
    "tennis racket", "bottle", "wine glass", "cup", "fork", "knife", "spoon",
    "bowl", "banana", "apple", "sandwich", "orange", "broccoli", "carrot",
    "hot dog", "pizza", "donut", "cake", "chair", "couch", "potted plant",
    "bed", "dining table", "toilet", "tv", "laptop", "mouse", "remote",
    "keyboard", "cell phone", "microwave", "oven", "toaster", "sink",
    "refrigerator", "book", "clock", "vase", "scissors", "teddy bear",
    "hair drier", "toothbrush",
]

CLASS_ZH = {
    "person": "人", "bicycle": "自行车", "car": "汽车", "motorcycle": "摩托车",
    "airplane": "飞机", "bus": "公交车", "train": "火车", "truck": "卡车",
    "boat": "船", "traffic light": "红绿灯", "stop sign": "停止标志",
    "bench": "长椅", "bird": "鸟", "cat": "猫", "dog": "狗", "horse": "马",
    "sheep": "羊", "cow": "牛", "elephant": "大象", "bear": "熊",
    "zebra": "斑马", "giraffe": "长颈鹿", "backpack": "背包", "umbrella": "雨伞",
    "handbag": "手提包", "tie": "领带", "suitcase": "行李箱", "frisbee": "飞盘",
    "skis": "滑雪板", "snowboard": "单板滑雪", "sports ball": "运动球",
    "kite": "风筝", "baseball bat": "棒球棒", "baseball glove": "棒球手套",
    "skateboard": "滑板", "surfboard": "冲浪板", "tennis racket": "网球拍",
    "bottle": "瓶子", "wine glass": "酒杯", "cup": "杯子", "fork": "叉子",
    "knife": "刀", "spoon": "勺子", "bowl": "碗", "banana": "香蕉",
    "apple": "苹果", "sandwich": "三明治", "orange": "橙子", "broccoli": "西兰花",
    "carrot": "胡萝卜", "hot dog": "热狗", "pizza": "披萨", "donut": "甜甜圈",
    "cake": "蛋糕", "chair": "椅子", "couch": "沙发", "potted plant": "盆栽",
    "bed": "床", "dining table": "餐桌", "toilet": "马桶", "tv": "电视",
    "laptop": "笔记本电脑", "mouse": "鼠标", "remote": "遥控器",
    "keyboard": "键盘", "cell phone": "手机", "microwave": "微波炉",
    "oven": "烤箱", "toaster": "烤面包机", "sink": "水槽", "refrigerator": "冰箱",
    "book": "书", "clock": "时钟", "vase": "花瓶", "scissors": "剪刀",
    "teddy bear": "泰迪熊", "hair drier": "吹风机", "toothbrush": "牙刷",
}


def class_zh(name):
    from .i18n import get_language
    if get_language() == "en":
        return name
    return CLASS_ZH.get(name, name)


class Detector:
    """基于 YOLOv8n ONNX 的本地检测器，线程安全。"""

    def __init__(self, model_path, conf=0.40, nms=0.45):
        self._lock = threading.Lock()
        self.net = cv2.dnn.readNetFromONNX(model_path)
        self.conf = conf
        self.nms = nms
        self.input_size = 640

    def set_thresholds(self, conf=None, nms=None):
        if conf is not None:
            self.conf = conf
        if nms is not None:
            self.nms = nms

    def _letterbox(self, img):
        h, w = img.shape[:2]
        r = min(self.input_size / h, self.input_size / w)
        new_w, new_h = int(round(w * r)), int(round(h * r))
        if (new_w, new_h) != (w, h):
            img = cv2.resize(img, (new_w, new_h), interpolation=cv2.INTER_LINEAR)
        dw = (self.input_size - new_w) / 2
        dh = (self.input_size - new_h) / 2
        top, bottom = int(round(dh - 0.1)), int(round(dh + 0.1))
        left, right = int(round(dw - 0.1)), int(round(dw + 0.1))
        img = cv2.copyMakeBorder(img, top, bottom, left, right,
                                 cv2.BORDER_CONSTANT, value=(114, 114, 114))
        return img, r, left, top

    def detect(self, frame_bgr):
        """返回 [{'class_id', 'label', 'zh', 'conf', 'box':(x1,y1,x2,y2)}]。"""
        h, w = frame_bgr.shape[:2]
        with self._lock:
            lb, r, left, top = self._letterbox(frame_bgr)
            blob = cv2.dnn.blobFromImage(lb, 1 / 255.0, (self.input_size, self.input_size),
                                         swapRB=True, crop=False)
            self.net.setInput(blob)
            out = self.net.forward()[0]  # (84, 8400)

        preds = out.T  # (8400, 84)
        boxes = []
        confs = []
        class_ids = []
        for row in preds:
            scores = row[4:]
            cls = int(np.argmax(scores))
            score = float(scores[cls])
            if score < self.conf:
                continue
            cx, cy, bw, bh = row[0], row[1], row[2], row[3]
            x1 = (cx - bw / 2 - left) / r
            y1 = (cy - bh / 2 - top) / r
            x2 = (cx + bw / 2 - left) / r
            y2 = (cy + bh / 2 - top) / r
            x1 = max(0, min(w, int(x1)))
            y1 = max(0, min(h, int(y1)))
            x2 = max(0, min(w, int(x2)))
            y2 = max(0, min(h, int(y2)))
            if x2 - x1 < 4 or y2 - y1 < 4:
                continue
            boxes.append([x1, y1, x2 - x1, y2 - y1])
            confs.append(score)
            class_ids.append(cls)

        detections = []
        if boxes:
            idxs = cv2.dnn.NMSBoxes(boxes, confs, self.conf, self.nms)
            if len(idxs) > 0:
                for i in np.atleast_1d(idxs).flatten():
                    i = int(i)
                    name = COCO_CLASSES[class_ids[i]]
                    detections.append({
                        "class_id": class_ids[i],
                        "label": name,
                        "zh": class_zh(name),
                        "conf": confs[i],
                        "box": (boxes[i][0], boxes[i][1],
                                boxes[i][0] + boxes[i][2], boxes[i][1] + boxes[i][3]),
                    })
        return detections


class MotionDetector:
    """基于帧差的移动侦测。"""

    SENS = {"low": 22, "medium": 14, "high": 8}

    def __init__(self, sensitivity="medium", min_area=400):
        self.prev = None
        self.threshold = self.SENS.get(sensitivity, 14)
        self.min_area = min_area

    def set_sensitivity(self, sensitivity):
        self.threshold = self.SENS.get(sensitivity, 14)

    def process(self, gray):
        """返回 (score, boxes)。score 为运动像素占比。"""
        gray = cv2.GaussianBlur(gray, (21, 21), 0)
        if self.prev is None:
            self.prev = gray
            return 0.0, []
        diff = cv2.absdiff(self.prev, gray)
        thresh = cv2.threshold(diff, self.threshold, 255, cv2.THRESH_BINARY)[1]
        thresh = cv2.dilate(thresh, None, iterations=2)
        contours, _ = cv2.findContours(thresh, cv2.RETR_EXTERNAL,
                                       cv2.CHAIN_APPROX_SIMPLE)
        boxes = []
        total = 0
        h, w = gray.shape
        for c in contours:
            area = cv2.contourArea(c)
            if area < self.min_area:
                continue
            total += area
            x, y, ww, hh = cv2.boundingRect(c)
            boxes.append((x, y, ww, hh))
        self.prev = gray
        return total / (w * h), boxes
