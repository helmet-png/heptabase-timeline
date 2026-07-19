' Launch Heptabase timeline server hidden and open browser
Set fso = CreateObject("Scripting.FileSystemObject")
Set sh = CreateObject("WScript.Shell")
Set env = sh.Environment("PROCESS")
env("HEPTA_TIMELINE_OPEN") = "1"
sh.CurrentDirectory = fso.GetParentFolderName(WScript.ScriptFullName)
sh.Run "pyw server.py", 0, False
