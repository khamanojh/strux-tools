#!/usr/bin/env python3
"""今日から7日分の日付を選び、「11/2(水) 19:00~21:00」形式で出力するショートカットを生成する。

使い方:
    python3 build_shortcut.py
    -> 候補日時.shortcut (署名済み) が同じフォルダに出来る
"""
import plistlib
import subprocess
import uuid
from pathlib import Path

HERE = Path(__file__).resolve().parent
NAME = "候補日時"
OBJ = "\ufffc"  # 変数埋め込み用のプレースホルダ文字


def uid():
    return str(uuid.uuid4()).upper()


def out_ref(action_uuid, name):
    return {"OutputUUID": action_uuid, "Type": "ActionOutput", "OutputName": name}


def attachment(action_uuid, name):
    return {
        "Value": out_ref(action_uuid, name),
        "WFSerializationType": "WFTextTokenAttachment",
    }


def var_attachment(var_name):
    return {
        "Value": {"Type": "Variable", "VariableName": var_name},
        "WFSerializationType": "WFTextTokenAttachment",
    }


def token_string(template, refs):
    """template 内の {0},{1}.. を refs[i]=(uuid,name) の変数に置き換える。"""
    s, ranges = "", {}
    i = 0
    while i < len(template):
        if template[i] == "{" and template[i + 2 : i + 3] == "}":
            r = refs[int(template[i + 1])]
            if isinstance(r, str):  # 名前付き変数
                ranges["{%d, 1}" % len(s)] = {"Type": "Variable", "VariableName": r}
            else:
                ranges["{%d, 1}" % len(s)] = out_ref(*r)
            s += OBJ
            i += 3
        else:
            s += template[i]
            i += 1
    return {
        "Value": {"string": s, "attachmentsByRange": ranges},
        "WFSerializationType": "WFTextTokenString",
    }


def action(identifier, params):
    return {
        "WFWorkflowActionIdentifier": f"is.workflow.actions.{identifier}",
        "WFWorkflowActionParameters": params,
    }


actions = []

# --- 1. 今日から7日分の日付ラベルを、改行区切りのテキストにする ----------
# ループや変数の書き換えを使わず、日ごとに「現在の日付 → 日数を足す → 整形」を並べる。
labels = []
for n in range(7):
    u_d = uid()
    actions.append(action("date", {"UUID": u_d, "WFDateActionMode": "Current Date"}))
    src = (u_d, "日付")
    if n > 0:
        u_a = uid()
        actions.append(action("adjustdate", {
            "UUID": u_a,
            "WFAdjustOperation": "Add",
            "WFDate": attachment(*src),
            "WFDuration": {
                "Value": {"Unit": "days", "Magnitude": str(n)},
                "WFSerializationType": "WFQuantityFieldValue",
            },
        }))
        src = (u_a, "調整された日付")
    u_f = uid()
    actions.append(action("format.date", {
        "UUID": u_f,
        "WFDateFormatStyle": "Custom",
        "WFDateFormat": "M/d(E)",
        "WFDate": attachment(*src),
    }))
    labels.append((u_f, "フォーマットされた日付"))

u_txt = uid()
actions.append(action("gettext", {
    "UUID": u_txt,
    "WFTextActionText": token_string("\n".join("{%d}" % i for i in range(7)), labels),
}))
u_lst = uid()
actions.append(action("text.split", {
    "UUID": u_lst,
    "WFTextSeparator": "New Lines",
    "text": attachment(u_txt, "テキスト"),
}))

# --- 2. 日付を複数選択 ----------------------------------------------
u_pick = uid()
actions.append(action("choosefromlist", {
    "UUID": u_pick,
    "WFInput": attachment(u_lst, "分割されたテキスト"),
    "WFChooseFromListActionPrompt": "候補日を選択(複数可)",
    "WFChooseFromListActionSelectMultiple": True,
}))

# --- 3. 時刻の選択肢(10:00〜22:00, 30分刻み)---------------------------
TIMES = [f"{h:02d}:{m:02d}" for h in range(10, 23) for m in (0, 30) if (h, m) <= (22, 0)]
u_tt = uid()
actions.append(action("gettext", {
    "UUID": u_tt,
    "WFTextActionText": "\n".join(TIMES),
}))
u_tl = uid()
actions.append(action("text.split", {
    "UUID": u_tl,
    "WFTextSeparator": "New Lines",
    "text": attachment(u_tt, "テキスト"),
}))

# --- 4. 選んだ日ごとに開始・終了を選ぶ --------------------------------
g2 = uid()
actions.append(action("repeat.each", {
    "GroupingIdentifier": g2, "WFControlFlowMode": 0,
    "WFInput": attachment(u_pick, "選択済み項目"),
}))
u_s = uid()
actions.append(action("choosefromlist", {
    "UUID": u_s,
    "WFInput": attachment(u_tl, "分割されたテキスト"),
    "WFChooseFromListActionPrompt": "開始時刻",
}))
u_e = uid()
actions.append(action("choosefromlist", {
    "UUID": u_e,
    "WFInput": attachment(u_tl, "分割されたテキスト"),
    "WFChooseFromListActionPrompt": "終了時刻",
}))
u_line = uid()
actions.append(action("gettext", {
    "UUID": u_line,
    "WFTextActionText": token_string(
        "{0} {1}~{2}",
        ["Repeat Item", (u_s, "選択済み項目"), (u_e, "選択済み項目")],
    ),
}))
actions.append(action("appendvariable", {
    "WFVariableName": "結果",
    "WFInput": attachment(u_line, "テキスト"),
}))
actions.append(action("repeat.each", {
    "GroupingIdentifier": g2, "WFControlFlowMode": 2, "UUID": uid(),
}))

# --- 5. 改行で結合 → コピー → 表示 ----------------------------------
u_join = uid()
actions.append(action("text.combine", {
    "UUID": u_join,
    "WFTextSeparator": "New Lines",
    "text": var_attachment("結果"),
}))
actions.append(action("setclipboard", {"WFInput": attachment(u_join, "結合されたテキスト")}))
actions.append(action("showresult", {
    "Text": token_string("{0}", [(u_join, "結合されたテキスト")]),
}))

workflow = {
    "WFWorkflowActions": actions,
    "WFWorkflowClientVersion": "2900",
    "WFWorkflowMinimumClientVersion": 900,
    "WFWorkflowMinimumClientVersionString": "900",
    "WFWorkflowIcon": {
        "WFWorkflowIconStartColor": 4282601983,
        "WFWorkflowIconGlyphNumber": 59511,
    },
    "WFWorkflowImportQuestions": [],
    "WFWorkflowInputContentItemClasses": [],
    "WFWorkflowTypes": [],
    "WFWorkflowHasShortcutInputVariables": False,
}

raw = HERE / f"{NAME}.unsigned.shortcut"
signed = HERE / f"{NAME}.shortcut"
raw.write_bytes(plistlib.dumps(workflow, fmt=plistlib.FMT_BINARY))
subprocess.run(
    ["shortcuts", "sign", "-m", "anyone", "-i", str(raw), "-o", str(signed)],
    check=True,
)
raw.unlink()
print(f"作成しました: {signed}")
