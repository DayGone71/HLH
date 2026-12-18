"GameMenu"
{
	"1"
	{
		"label" "#GameUI_GameMenu_ResumeGame"
		"command" "ResumeGame"
		"OnlyInGame" "1"
	}
	"2"
	{
		"label" "#GameUI_GameMenu_NewGame"
		"command" "OpenNewGameDialog"
		"notmulti" "1"
	}
	"3"
	{
		"label" "#GameUI_GameMenu_LoadGame"
		"command" "OpenLoadGameDialog"
		"notmulti" "1"
	}
	"4"
	{
		"label" "#GameUI_GameMenu_SaveGame"
		"command" "OpenSaveGameDialog"
		"notmulti" "1"
		"OnlyInGame" "1"
	}
	// --- Test chambers: each entry loads one test map, no console needed ---
	// To add one: copy a block, give it the next number, change label and map name.
	"5"
	{
		"label" "Test 1 - Number Five"
		"command" "engine map hanoch_puzzle_murderer"
		"notmulti" "1"
	}
	"6"
	{
		"label" "Test 2 - The Operator"
		"command" "engine map hanoch_puzzle_operator"
		"notmulti" "1"
	}
	"7"
	{
		"label" "Lab - Permit plaza"
		"command" "engine map hanoch_plaza_test"
		"notmulti" "1"
	}
	"8"
	{
		"label" "Lab - Scanner room"
		"command" "engine map hanoch_scanner_test"
		"notmulti" "1"
	}
	"9"
	{
		"label" "Act 2 - Battle Map 1"
		"command" "engine map hanoch_battle_01"
		"notmulti" "1"
	}
	"10"
	{
		"label" "#GameUI_GameMenu_Options"
		"command" "OpenOptionsDialog"
	}
	"11"
	{
		"label" "#GameUI_GameMenu_Quit"
		"command" "Quit"
	}
}
