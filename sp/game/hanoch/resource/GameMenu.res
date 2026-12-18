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
		"label" "Lab - Permit plaza"
		"command" "engine map hanoch_plaza_test"
		"notmulti" "1"
	}
	"7"
	{
		"label" "Lab - Scanner room"
		"command" "engine map hanoch_scanner_test"
		"notmulti" "1"
	}
	"8"
	{
		"label" "#GameUI_GameMenu_Options"
		"command" "OpenOptionsDialog"
	}
	"9"
	{
		"label" "#GameUI_GameMenu_Quit"
		"command" "Quit"
	}
}
