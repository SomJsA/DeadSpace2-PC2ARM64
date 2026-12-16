"""Local test for import transactions, without Android or network access."""
from pathlib import Path
import subprocess
import shutil

root = Path(__file__).resolve().parents[2]
src = root / "work/android/java/io/github/ds2port"
test = root / "work/build/r32-probe"
test.mkdir(parents=True, exist_ok=True)
stub = test / "Log.java"
stub.write_text("""package android.util;
public class Log {
 public static void i(String t,String s) {}
 public static void w(String t,String s,Throwable e) {}
}
""", encoding="utf8")
subprocess.run(["javac", "-encoding", "UTF-8", "-d", test, stub,
    src/"ContentPacks.java",src/"DataImport.java",src/"WifiImportServer.java",
    root/"work/tests/TestContent.java"],check=True)
subprocess.run(["java","-ea","-cp",test,"io.github.ds2port.TestContent",test,root/"inputs/game"],check=True)
if shutil.which("node"):
    for mode in ["patch", "full"]:
        js=(test/f"{mode}-client.js").read_text(encoding="utf8")
        expected="true" if mode=="full" else "false"
        check = """
if (!allowed.test('DS2DAT2.DAT') || !allowed.test('markerpatch.ini') || allowed.test('game.dll')
    || allowed.test('backup/DS2DAT2.DAT') || allowed.test('DS2DAT4.DAT')
    || allowed.test('movies/en/Trio_FrontEnd.vp6') !== FULL || allowed.test('DS2DAT1.DAT') !== FULL)
    throw Error('bad Wi-Fi filter');
""".replace("FULL",expected)
        subprocess.run(["node","-"],input="const document={getElementById:()=>({})};\n"+js+"\n"+check,
                       text=True,encoding="utf8",check=True)
        print("PASS browser client and file selection:",mode)
