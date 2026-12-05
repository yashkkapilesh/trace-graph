# Record a terminal demo GIF with vhs (https://github.com/charmbracelet/vhs):
#   pip install -e . && vhs docs/demo.tape
Output docs/demo.gif
Set FontSize 16
Set Width 1200
Set Height 760
Set Theme "GitHub Dark"
Set TypingSpeed 40ms

Type "trace-graph --demo | head -26"
Enter
Sleep 4s
Type 'trace-graph why "export button" --demo'
Enter
Sleep 4s
Type 'trace-graph impact "#45" --demo'
Enter
Sleep 3s
