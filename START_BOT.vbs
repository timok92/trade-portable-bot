Set sh = CreateObject("WScript.Shell")
sh.CurrentDirectory = "C:\Users\DiRu\Desktop\trade-portable"
sh.Run "cmd /c py -3.12 -u app\bot\run.py >> logs\bot.out 2>&1", 0, False
