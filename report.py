#!/usr/bin/env python3
"""授業メモ → 「良かった点」「課題点」レポート生成 (claude -p を使用)

使い方:
  python3 report.py memo.txt        # テキストファイルから
  pbpaste | python3 report.py       # クリップボード(Docからコピー)から
  python3 report.py memo.txt -n "A君"   # 生徒名を指定(出力に使う場合)
"""
import argparse, subprocess, sys, re, shutil, os, getpass
from pathlib import Path

MIN_LEN, MAX_LEN = 45, 115   # 見本は55〜105字。100字前後を上限の目安に
RETRY = 2
HERE = Path(__file__).parent

PROMPT = """あなたは学習塾の講師です。以下の授業メモから、保護者向け授業レポートを作成してください。

# ルール
- 「良かった点」と「課題点」の2項目を、それぞれ100字前後(長くても110字以内、短い項目は60字程度でもよい)で書く
- メモに書かれている事実だけを使う。推測や創作はしない
- 課題点は否定的になりすぎず、次にどうすればよいかが伝わる書き方にする
- 全ての文の語尾を「です・ます」体に統一する(「〜である」「〜だ」「〜してほしい」などの常体は使わない)。それ以外の言い回しは下の見本に合わせる。{name_rule}
- 出力は次の2行の形式のみ。余計な前置きや解説は書かない

良かった点: ...
課題点: ...
{examples}
# 授業メモ
{memo}
{feedback}"""


def load_examples():
    p = HERE / "examples.txt"
    if not p.exists() or not p.read_text().strip():
        return ""
    blocks = [b for b in re.split(r"\n\s*\n", p.read_text().strip()) if b.strip()]
    return "\n# 文体の見本(過去のレポート。この雰囲気に合わせる)\n" + "\n\n".join(blocks[-8:]) + "\n"


def call_claude(prompt):
    exe = shutil.which("claude") or str(Path.home() / ".local/bin/claude")
    r = subprocess.run(
        [exe, "-p", "--tools", "", "--no-session-persistence"],
        input=prompt, capture_output=True, text=True,
        env={**os.environ, "USER": os.environ.get("USER") or getpass.getuser()},  # ショートカット起動時はUSERが無くログインを見失う
    )
    if r.returncode != 0:
        raise RuntimeError(f"claude の実行に失敗しました:\n{r.stderr}")
    return r.stdout.strip()


def parse(text):
    g = re.search(r"良かった点[:：]\s*(.+)", text)
    k = re.search(r"課題点[:：]\s*(.+)", text)
    return (g.group(1).strip(), k.group(1).strip()) if g and k else None


def copy(s):
    subprocess.run(["pbcopy"], input=s, text=True)


def wait(msg):
    try:
        with open("/dev/tty") as t:   # stdinがパイプでもキー入力を受け付ける
            print(msg, end="", flush=True); t.readline()
    except OSError:
        pass


def generate(memo, name=None):
    """(良かった点, 課題点, 警告 or None) を返す"""
    name_rule = (f"文中で生徒を指すときは必ず「{name}」と書く" if name
                 else "生徒の名前や「お子様」などの呼称は一切書かず、主語は省略する。メモに名前があっても使わない")
    feedback, result, out = "", None, ""
    for _ in range(RETRY + 1):
        out = call_claude(PROMPT.format(name_rule=name_rule, examples=load_examples(), memo=memo.strip(), feedback=feedback))
        result = parse(out)
        if result and all(MIN_LEN <= len(x) <= MAX_LEN for x in result):
            return (*result, None)
        if result:
            feedback = f"\n# 修正指示\n前回は {len(result[0])}字/{len(result[1])}字でした。各項目を110字以内、45字以上に収めてください。\n"
    if not result:
        raise RuntimeError(f"出力の形式を解釈できませんでした:\n{out}")
    return (*result, "文字数が範囲外です。手で調整してください。")


def save_example(good, issue):
    p = HERE / "examples.txt"
    text = p.read_text() if p.exists() else ""
    n = len(re.findall(r"^\[例\d+\]", text, re.M)) + 1
    with p.open("a") as f:
        f.write(f"\n[例{n}]\n良かった点: {good}\n課題点: {issue}\n")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("file", nargs="?", help="メモのテキストファイル(省略時は標準入力)")
    ap.add_argument("-n", "--name", default=None, help="生徒の呼び方(省略時は名前も「お子様」も使わず主語を省く)")
    a = ap.parse_args()

    memo = Path(a.file).read_text() if a.file else sys.stdin.read()
    if not memo.strip():
        sys.exit("メモが空です")
    try:
        good, issue, warn = generate(memo, a.name)
    except RuntimeError as e:
        sys.exit(str(e))

    print(f"\n【良かった点】({len(good)}字)\n{good}\n\n【課題点】({len(issue)}字)\n{issue}\n")
    if warn:
        print("⚠ " + warn)
    copy(good); wait("「良かった点」をコピーしました → Formに貼って Enter で次へ ")
    copy(issue); print("「課題点」をコピーしました")


if __name__ == "__main__":
    main()
