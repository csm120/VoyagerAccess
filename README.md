# Voyager Access

Voyager Access makes Star Trek: Voyager - Across the Unknown playable with a screen reader. It speaks the menus, the difficulty and Q Trials setup screens, dialogue, tutorials, objectives, ship rooms, the System and Sector Maps, point of interest events, away missions, battles, the tech tree, side mission requests and your resources through NVDA or JAWS, and adds keyboard controls where the game only offers a mouse or a controller, such as building rooms and giving orders in battle.

The whole free Steam demo has been played through to its end with it, and it works with the full game too. It is built by a blind player for blind players, so expect a few gaps. If something is silent or a key does nothing, please tell us.

## Not official

Voyager Access is a free, unofficial fan project. It is not made, endorsed or supported by Daedalic Entertainment, gameXcite, CBS Studios or Paramount. Star Trek and related marks are trademarks of CBS Studios Inc. Voyager Access does not include any of the game's files; you need your own copy of the game from Steam.

## Getting started

Voyager Access does not include the game. You get the game from Steam first, then add Voyager Access to it.

1. Make sure you have Windows 11 (64-bit), which is what Steam lists for the game, and NVDA or JAWS running. Without a screen reader, Windows' own speech is used.
2. If you don't have Steam yet, [get Steam from its official site](https://store.steampowered.com/about/), install it and sign in. A Steam account is free.
3. In Steam, install [Star Trek: Voyager - Across the Unknown](https://store.steampowered.com/app/2643390/). You can buy the full game, or install the free demo from the same store page; Voyager Access works with either.
4. Once the game (or the demo) has finished installing, install Voyager Access as described in the next section.

Already ran the Voyager Access installer before you had the game? That's fine. Once the game is installed, open the Start menu, go to Voyager Access, and choose "Add Voyager Access to the game", which adds it and starts the game. Running the installer again works too.

## Installing

1. [Download the Voyager Access installer](https://github.com/csm120/VoyagerAccess/releases/latest/download/VoyagerAccessSetup.exe). This link always gets the newest version.
2. Open the file you downloaded. The installer is signed by Web Friendly Help LLC. Windows may still say "Windows protected your PC" for a while, because the download is new to it; if it does, choose More info, check that the publisher is Web Friendly Help LLC, then choose Run anyway.
3. The installer finds the game in Steam and adds Voyager Access to it, then tells you when it is ready.
4. Start the game from Steam as usual. Speech starts when the game loads.

While the installer adds Voyager Access to the game, Steam closes for a moment and starts again by itself. You don't need to answer anything. The installer does this to change two things in the game's launch options in Steam:

1. Voyager Access starts whenever you start the game.
2. The game uses DirectX 11, because some computers crash when it uses DirectX 12.

If you are playing another game through Steam at that moment, the installer waits until that game closes.

If the game is not installed yet, the installer says so and offers to open the game's page in Steam. Install the game, then add Voyager Access as described under Getting started.

You don't need to do anything after installing:

1. Voyager Access starts by itself when you start the game from Steam, and stops when you close the game. Nothing of it runs when you are not playing. If the game was started some other way, or Steam lost its launch options, the mod starts the speech itself about 15 seconds after the game loads ("Voyager Access speech started.").
2. If a game update removes Voyager Access from the game, Voyager Access puts itself back before the game starts.
3. If you uninstall Voyager Access, the game's launch options in Steam go back to how they were before you installed it.

Voyager Access also keeps itself up to date. It checks for a new version when the game starts, and every 10 minutes while you play. When it finds one:

1. If it finds the update right after the game starts, it waits for the main menu, then closes the game, updates and starts it again by itself. If you have already loaded a game by then, it leaves your game alone and works as in step 2.
2. Otherwise you hear that the update is ready. It installs when you close the game, or you can press F12 to restart the game and install it right away. Because the game only saves at story points, Voyager Access never closes a game you are playing unless you press F12.
3. After an update, you hear which version you now have.
4. If an update's setup could not finish, you hear so at the next start, and Voyager Access does not close the game for it again; it tries once more when you close the game, or when you press F12. If it fails a second time, you are told to download the installer from the GitHub releases page and run it yourself.
5. If you start the game again before an update has installed, the update waits, and you hear that it installs when you close the game.
6. If the game will not close for an update, Voyager Access says so and keeps speaking; the update installs when you close the game.

## What's new

Every release is described in plain words in [What's new in Voyager Access](docs/WHATS_NEW.md), newest first.

## Keys

Press F1 anywhere in the game to hear the keys for the screen you are on. Press Control+F1 for a list of every key, grouped by screen, which you move through with Up and Down Arrow; Backspace closes it.

Everywhere:

1. F1: help for this screen. Control+F1: every key.
2. I: where you are and what is selected.
3. O: your current objective. In a battle, the battle's goal.
4. C: hull, warp core integrity, resources (cargo), crew, work teams, fuel, energy, battery and morale, as a list. The hull and each resource say their maximum, and a resource at its maximum says "storage full", since anything more you collect is lost. While the warp core is damaged, its line says how much it repairs each cycle, so C tells you when the repair is done. The hull says what changes it each cycle, like "plus 3 per cycle from repairs".
5. N: a list of places to go: ship, System Map, Sector Map, Overview, Research, Wait one cycle, and Tutorials (every tutorial you have seen so far). Research says how far the current research has got, as the game's bar shows it: "Research, in progress, 29%". The Overview's long tabs (Warp Core, Morale and Combat) open on their figures, and Up and Down read every line, the game's explanations included.
6. V: switch between the ship and the System Map.
7. H: answer a waiting call, from the ship or the System Map. With one call waiting, H answers it at once; with two or more, the list opens and Enter answers the one you're on.
8. R: repeat the last line, tutorial or window.
9. Escape: the game's own back and pause menu, just as for anyone else. Backspace closes a list Voyager Access opened without bringing up the pause menu. With nothing smaller to go back from, Backspace also closes a room window or the Overview, and on the pause menu it resumes the game. The C, Control+F1, Control+F12, J and Shift+J lists also close by themselves when an event, a conversation or the main menu comes up, so the arrows move in what has just opened, and the J and Shift+J lists close when you leave the ship view.
10. F12: check for a Voyager Access update now. If one is found, you hear that it is ready; press F12 again to restart the game and install it.
11. Control+F12: what's new in Voyager Access.
12. Backtick (the key left of 1): copy a troubleshooting report to the clipboard. If speech has stopped altogether, the Start menu's Voyager Access folder has "Copy a troubleshooting report", which works without the game.

Menus and settings:

1. Up and Down Arrow move through the items; Home and End go to the first and last. At either end of a list, the arrow says the item you are on again.
2. Enter selects. Backspace goes back.
3. Left and Right Arrow change a setting's value, or switch a window's tabs.

Starting a game in the full game:

1. On the main menu, Enter on CAMPAIGN (or Q TRIALS, or YEAR OF HELL from the game's Year of Hell DLC) opens three profiles. Enter on a profile, then on NEW CAMPAIGN (or NEW Q TRIAL). A profile with a game in it lists Continue Game, Load Autosave, Restart Sector and Delete Profile.
2. The difficulty window is a list of the four modes, each read with its description and what it changes. Enter on a mode starts the game.
3. Custom opens Custom Difficulty Settings: Up and Down Arrow move through the three presets, every setting with its value and description, and Start Game. Left and Right Arrow change a setting. Enter on Start Game holds it down for you. Escape goes back.

Q Trials setup: the ship and its numbers are read when the setup opens, and Left and Right Arrow change ship. Up and Down Arrow move through the captain, the hero slots, the Q Modifier, the Q Challenges level and Start Game. Enter on any of them opens its list of choices, and Enter picks one; locked choices say so. In the hero list, Enter chooses or removes a hero and says how many you have, and Confirm closes the list.

Leaving a sector in Q Trials: the way out is usually the game's Leave Sector window, not a place on the System Map or the Sector Map. A few sectors have you leave another way, such as a prompt on the Bridge, and their goal says so. L, the game's own key, opens it (so does N, then Leave sector); Up and Down Arrow go through the exits, and Enter takes the one you are on (the game wants it held; Voyager Access holds it for you). When a goal tells you to leave the sector, Voyager Access reminds you of L the first two times. When you fly the Equinox, the mod's lines about your ship name the Equinox.

Dialogue and cutscenes:

1. Enter continues. If the game holds a line for a moment in the story, Enter says "The line has not moved on yet." When the game stalls just as you press Enter and ignores it, Voyager Access presses again for you. When choices appear, Up and Down Arrow move between them and Enter picks one. A major decision, which the game wants held down, is held for you.
2. Shift+Enter skips ahead in a dialogue, or skips a cutscene. When Enter starts a cutscene, you hear "Cutscene. Shift+Enter skips it." A story card, like "Into the Badlands", has nothing to skip to, so there Shift+Enter just reminds you that Enter continues.
3. Narration over a scene: the openings of a new campaign or a Q Trial are voiced in the game, so Voyager Access stays quiet and R repeats the last line. An ending's Admiral's Log has no voice, so it is read a line at a time, and then each crew member's card is read with its title and text, followed by "Continue". Shift+Enter skips a scene.

Ship view:

1. Up and Down Arrow change deck; Left and Right Arrow move between the rooms on a deck. Each room says how many spaces wide it is, its state and, when a hero is posted there, the hero's name.
2. Home and End go to the first and last room on the deck.
3. J: a list of all the ship's rooms, each with its name first, then its state and deck, opening on the room you are on; empty building space side by side on a deck is one entry, with its width; Enter goes to one. The game's pointer goes to each room as the list says it, so E acts on the room you just heard. Page Up, Page Down, Left or Right Arrow close the list and move in the ship view from the room the list is on.
4. Shift+J: the same kind of list with only the rooms that need repair (damaged, ruined, or under repair, paused or not), plus any finished repair or build waiting for Enter: those come first, then damaged rooms, then repairs under way, ruined rooms last. It says "No rooms need repair" when there are none. Shift+J or Backspace closes it.
5. Enter opens the room. Its window reads its state and the energy it uses, then the button you are on, then the room's description; any key skips the description, and R reads the whole window. Each button reads what it costs, which costs the ship cannot pay ("40 Duranium not enough"), and why it cannot be used yet. Left and Right Arrow switch the room's tabs. On a Heroes tab, each hero you can assign says their skills, the bonus they would give the room, and the room they already work in, like "Chakotay, assigned to Mess Hall". In a Shuttle bay, each Build entry names the shuttle it builds, like "Build Delta Flyer", and a shuttle being built says so, like "Building Class 2 Shuttle. 12 cycles left." Escape closes the room.
6. A ruined room or empty building space opens a ring of actions; Up and Down Arrow move through it and Enter picks one. On empty space, each room you could build says its name, why it can't be built if it can't (for a missing technology, which one to research and in which category, or "not yet revealed" when the tech tree still hides it), what it costs to build, how many spaces wide it is and whether it fits there, then what it does and its description, and Enter builds it. Escape closes the ring.
7. The game's own room keys act on the room you moved to, and each room says which it offers: E is its quick action, F upgrades it and T demolishes it. A tap of E switches power; repairing, clearing debris, upgrading and demolishing take the key held down, so those rooms say "Hold E: Repair" or "Hold F: Upgrade". "Hold T: Demolish" also says how much empty space side by side it would leave on that deck, like "leaves 7 spaces empty side by side", counting the room and any empty spaces touching it, so you can plan a rearrangement before you demolish anything. When every work team is busy, the repair line ends "No available work team", since the game won't start a repair without one. When the game turns an upgrade down for missing resources, you also hear what is short, like "Upgrade needs: Dilithium, 5 of 20", whether you held F or pressed Upgrade on the room's Management tab.

System Map and Sector Map:

1. Up and Down Arrow move through the points of interest, or the star systems on the Sector Map. Each says whether it has been scanned and which resources it has. A star system also says how many of its points are done, like "6 of 13 points done", as its marker shows.
2. Enter on the System Map picks the place in the game, so you hear the game's own details for it, then "Menu" and a list of actions: Scan, or Set course. On the Sector Map Enter goes straight to the list. Set course puts the pointer on the place and holds the game's own Set course, the way a mouse player does; if the game doesn't take it after two tries, the mod asks the game to fly there directly. When the game refuses a course, you hear its reason, like "You cannot travel here: Progress main story to unlock". While you travel you hear when you are under way, halfway and arrived; I adds the trip's progress.
3. Shift+Enter on a point of the System Map, or a system of the Sector Map, sets course to it at once, without the list. In a conversation or cutscene, Shift+Enter still skips.

Point of interest events: each option reads its reward, its risk, and its chances of a good or bad outcome. Where an option can take a hero (Q Trials), it names the hero who will go, with that hero's chances; Left and Right Arrow choose No hero or a hero free to go, and Enter sends that one, or says the hero can no longer go. The options say how many are locked, and R reads each locked option in full, with what it needs, and R again reads the event; with no locked options, R reads the event.

Tech tree (from the Science Laboratory, or Research in the N list): Up and Down Arrow move through the tiers and technologies, Left and Right Arrow switch category, and Enter opens one, reading its cost and description; Enter again begins the research. A technology you can't afford yet says what is short, like "Missing resources: research points, 52 of 130". When the tree opens it says what is being researched, like "Researching Bio Laboratory, 74%". Left Arrow from the first category opens A to Z, every technology in one list; Enter there opens the technology and keeps you in A to Z. R repeats where you are, Backspace closes the tree, and C tells you resources aren't shown there. A room's upgrade that needs a technology names it too.

Away missions: on the team selection, Up from the first slot goes through the recommended skills, traits and each challenge, one line at a time. Once every slot is filled, the game starts the mission when you press Enter on any slot, so the slots say "Team complete. Enter starts the mission." To change a hero then, press Backspace on their slot to empty it, and Enter on the empty slot to choose someone else. In the mission itself, each choice is a task, and Up and Down Arrow move through the tasks, the heroes under each and its Lock In or Confirm. A task line says the skill and the number it needs, its reward and any danger ("Task 3 of 3: Break the illusion of the wall. Engineering 30. Reward 150 Deuterium. Select one or more heroes below."), and a choice the game outlines in gold says "Major decision"; each hero says only their own number ("Harry Kim, 25"), so you can compare them. Left and Right Arrow, or Page Up and Page Down, jump between tasks. Enter selects or removes a hero, or confirms. With two or more heroes on a task you hear the team's total, and the chance is said as "Will succeed" with the chance of a critical success, or as a success chance when the team falls short. The result and the mission summary are read for you, and Up or Down Arrow says them again.

Battles: in the hero setup before a battle, each filled combat slot, and each hero in the list you choose from, says the hero's combat ability with what it does. Enter opens Orders, and the order wheel is a list (attack a system of the enemy ship, defend a side, repair, flee). Each page of the wheel says its name and opens on the option you chose last there, so Offensive Actions is one Enter away once you have used it; R reads the whole page. On the attack page, each enemy system says its side, its health and that side's shield on the ship you are targeting, like "Engines, starboard, 14 health, shield down", so you can pick a system whose shield is already gone. On the defend page, each side says Voyager's own shield there, like "Defend Bow, shield 100%" or "Defend Port, shield down". I says each ship's hull as a percentage, your order, your torpedoes and whether the battle is paused; I twice reads everything, with shields, systems, the enemies (and which have surrendered, fled or been destroyed), your ally, the heroes' abilities, energy and the goal. K reads just the abilities, each with its key and whether it's ready, or "unavailable" when the game shows one disabled, in the order you can use them: ready ones first, then the one ready soonest. A system being repaired says "repairing", and you hear "torpedo incoming" when one is on its way, with the system it is aimed at, like "Torpedo incoming, Weapons". The game's own keys work too: Space pauses, 1 to 6 use the heroes' abilities, Tab changes target, Shift fires a torpedo, and the arrows move energy (which also resumes a paused battle). The target is said with its hull, how far away it is, whether your phasers reach it at full strength, and its place among the enemies, like "Target: Borg Queen, hull 1,995 of 1,995, 6000 away, phasers weakened past 2000, 1 of 1", when the battle starts and each time it changes. The mod never picks a target for you. When the game refuses an action with "Out of Range", the mod adds the target's name and distance. Each torpedo's result is said when it lands, yours and the enemy's: the side it hit and whether shields took it, like "Torpedo hit, bow shields", "Enemy torpedo hit, port hull" or "Torpedo missed". Target changes, abilities becoming ready (with their key), pauses, each ship's hull dropping past 75, 50, 25 and 10 percent, a shield side of either ship falling to half ("Vidiian, port shield 48%"), an enemy shield side going down, the enemy system you targeted at half health, knocked out ("Kazon Raider, Weapons, starboard disabled") and working again, Voyager's own systems knocked out and working again, an enemy ship destroyed, surrendering or fleeing, by name ("Borg Probe destroyed", "Kazon Carrier fled"), and the game's other battle messages ("Enemy shields destroyed, Captain.", once per ship) are spoken as they happen. Enter on Proceed in the Auto Resolve window says "Resolving combat." while the game works out the battle. The battle result says the result and hull, what you gained and the damaged rooms first, then the injuries, with heroes by name and the crew as a count ("Injuries, 14: Neelix, Joe Carey and 12 crew"); the crew's names come last.

Side mission requests read who is asking, what they want and the time limit, then the choices. Enter picks a choice only once you have heard it; an Enter before that, or after another key spoke over it, reads the choice to you first.

Tutorials are read aloud and stay open until you press Enter, so R can read them again. While one is open, Up and Down Arrow move through the tutorials you have seen, each read with its title, and the other arrows remind you that Enter closes it. When two open at once, each is read with its own title, and closing one names the one still open. A tutorial that opens on top of a window is read first, then the window behind it.

A repair or build that is finished but waits for you to press Enter on its room is said in any view, like "Holo deck, repairing, ready, Enter finishes it, decks 4 to 6".

Personal logs are read with their title and tab. When the game has a recording for a log, its narrator reads it; when it has none (the Year of Hell logs), the mod reads the log's text after a second.

When the warp core has dropped to Gray Mode after you ran out of Deuterium and you have enough again, the game's "Warp Core in Gray Mode" window is read with its three buttons: Stay in Gray Mode, Enter Ship (Main Engineering's warp core tiers, where Up moves to Tier 1) and Restore.

What the mod says on its own (a scan result, an objective, a conversation that starts by itself) isn't cut off by the next thing it says on its own; any key you press still cuts it off, except your screen reader's own commands (NVDA+Up Arrow and the like).

## Uninstalling

Use Windows Settings, Apps, Installed apps, Voyager Access, Uninstall. The uninstaller takes Voyager Access out of the game folder and puts back anything it replaced, removes the DirectX 11 setting if it added it, and leaves the game exactly as it was. It also removes any downloaded Voyager Access updates.

Close the game first, and any other game running in Steam, because the uninstaller has to restart Steam to put the launch options back. If it cannot, it says so and nothing is uninstalled, so Steam is never left starting a Voyager Access that is gone. If Steam's settings file cannot be changed, for example because it is set to read-only, the uninstaller names the file and stops; clear Read-only in that file's Properties and uninstall again. If it cannot take all of its files back out of the game folder, it asks whether to uninstall anyway; if you choose Yes, Steam's "Verify integrity of game files" puts the game's own files right afterwards.

## License

Voyager Access's own code is under the MIT License (LICENSE). It includes RE-UE4SS, Tolk and the NVDA Controller Client under their own licenses; see THIRD-PARTY-NOTICES.txt.

## For developers

The mod is UE4SS Lua in mod/VoyagerAccess. The Windows program that speaks, reads keys and installs is Python in voyager/. Keyboard rules are in docs/keyboard.md, and the installer build in installer/. Building needs the UE4SS release zip and Tolk's DLLs in a vendor/ folder (see installer/build_payload.py and installer/VoyagerAccess.spec).
