extends SceneTree
const Bank=preload("res://tail_bank.gd")
func _initialize():run.call_deferred()
func run():
    var args:=OS.get_cmdline_user_args()
    var bank:=Bank.load_bank(args[0])
    if bank.size()!=4:quit(2);return
    quit()
