# Keyboard rules for Voyager Access

Casey's rules for how the mod's keys behave (2026-10-10). Every new screen
follows them.

1. Anything that is a list moves with Up and Down Arrow: menus, settings,
   rooms, points of interest, action lists. This is true whatever the screen's
   layout: a screen reader user cannot tell whether things sit side by side
   or one above another (Casey, 2026-10-11), so a row of buttons is a list
   too. focus.lua enforces it: when Up or Down leaves focus where it was, the
   mod moves to the previous or next on-screen button of the same window.
   Only true grids (ship decks and rooms) use Left and Right to move.
2. Home and End go to the top and bottom of any list or menu, unless the game
   itself uses the key there. (Checked 2026-10-10: the game binds neither
   anywhere.)
3. Left and Right Arrow change a value (settings), and are not used to move
   through lists. Exception: the ship view is a grid, so Up and Down change
   deck and Left and Right move along it (Casey, 2026-10-11: Page Up and Page
   Down are hard to find on laptops).
4. Enter does the selected thing. Where a thing has more than one action,
   Enter opens a short list of its actions instead.
5. Backspace goes back, or closes a list the mod opened, or, with nothing
   else to go back from, closes a room window or the Overview as Escape
   does; on the pause menu it resumes the game. Escape is the
   game's: it opens the pause menu where the game does. If a list the mod
   opened is up, Escape closes it too, and the pause menu stays (Casey,
   2026-10-23: the mod no longer clicks it away).
6. F1 says the keys for the current screen. No "Press F1 for help" hint is
   spoken on screens (Casey, 2026-10-11: it repeated on every screen).
7. O reads the current objective; C reads the resources (cargo) as a list,
   and Enter on a line lists its details as the game's tooltip shows them
   (description, capacity, production, morale's causes and reachable
   maximum, threat against your strength; Backspace goes back); R repeats the
   last line, tutorial or card; R again within 5 seconds goes back one message
   further each time ("Earlier: ..."). After the first reading, objectives announce
   only what changes ("Done: ...", "Mission ended: ...", "New mission: ...");
   O reads the whole list. C also says each resource's storage limit, for
   example "Duranium 100, max 100, storage full" (full at the limit), and
   the hull's maximum, "Hull 400, max 400". The limits are read from the
   game each time.
8. Never describe anything by color. A chance bar is read as its outcomes and
   their chances (excellent, good, average, bad, terrible), after the
   rewards, worded "70% chance of a good outcome, 30% chance of a bad
   outcome" (Casey, 2026-10-11), rounded to fives. No summary word goes in
   front: the bar has none (Casey, 2026-10-23). A bar with one outcome is
   not read.
9. A key the mod uses must be unbound in the game in that context
   (the game's own key bindings), because the game also receives it.
10. Key hints the mod adds to a reading ("Left and Right choose another",
   "R repeats the line", "Enter to choose a hero") are said the first two
   times only, counted across sessions in hints.txt; F1 and Ctrl+F1 still list
   every key (Casey, 2026-10-19: "once or twice is fine").

## Keys in use

1. Everywhere: F1 help, O objective, C resources, energy and morale, V ship view or System Map, N navigation list, H a waiting call,
   I where am I, R repeat, Ctrl+F12 what's new (a list, like C), Ctrl+F1 every key (a list, grouped by screen; hotkeys.lua keeps it in step with this file). Backtick (the key left of 1) copies a report for
   troubleshooting to the clipboard (the helper's job, like F12). F12 belongs to the helper, not the mod: after an
   update is offered it restarts the game to install it; otherwise it checks for an update
   now and says what it found (a found update is offered, never installed
   by that same press).
   V, and N's Ship view and System map, wait while a course is being set
   ("Setting course, one moment."), say "Close the window first" or "Cannot
   switch view here" over a window, conversation or cutscene, and say
   "Already on the System map." or "Already in the ship view." when that
   view is up. When the game keeps the map during a trip, V says "The view
   did not change while Voyager travels." and the trip's progress.
2. Menus and settings: Up, Down, Home, End, Enter, Backspace; Left and Right
   change a setting. Menu items and room buttons say their position, for
   example "Dismantle, 2 of 3". Enter on a choice already in use, such as
   the Mess Hall's ration, says "Already selected."
3. Dialogue: Enter continues, Shift+Enter skips ahead. On a line with no
   choices, Up, Down, Home and End say the line again ("Enter continues."
   the first times). When the game holds a line and Enter does not move it
   on, the mod says "The line has not moved on yet." When a call comes in, the mod says "Incoming call. To
   answer, press H." H, in the ship view or System Map, answers the waiting
   call at once ("Incoming call: <name>", then the conversation). When two
   or more calls are waiting, H opens the game's call list instead; Up and
   Down choose a call, and Enter on it starts the conversation. With no call, H
   says "No incoming call". N still lists "Incoming calls" while a call is
   waiting, in the game's own order. N's Research item says the progress
   bar the game shows on its Research button: "Research, in progress, 40%",
   "Research, paused, 40%", and the analysis bar the same way.
4. Cutscene: Shift+Enter skips.
4a. Tutorials: N, then Tutorials, opens the game's tutorial library. While
   a tutorial is open, Up and Down move through the tutorials seen so far,
   each read with its title; R repeats it and Enter closes it. Two
   tutorials opened at once are read one after the other, and closing one
   names the one left.
5. Ship view: Up and Down (or Page Up and Page Down) change deck, Left and
   Right move along it, Home and End go to the ends of the deck, Enter opens
   a room. An empty building space says how wide the gap is, for example
   "Empty building space, 2 spaces wide" (Casey, 2026-10-26). In a room window: Up and Down through its buttons, Left and Right
   switch tabs, Escape closes it (the game's own Escape). Closing a room's
   hero list without choosing, with Backspace or Escape, takes the hero out
   of the room, as the game does; the mod says "removed" (Casey,
   2026-10-23). Sickbay's Manage Patients tab reads
   each patient with their condition and the cycles to recover; a quarters
   room opens on how many live there and how many are injured or sick,
   and R (or switching to its Crew Info tab) reads each inhabitant with
   their condition and where they work; the Bridge's
   Combat Allies tab reads the ally's combat power, recruitment cost and
   upkeep. Rooms say their
   place on the deck ("3 of 6"). J lists the ship's rooms (not ruined rooms
   or turbolifts), each name first, then state and deck ("Engineering
   Office, on, Deck 5, 14 of 35"), opening on the room you are on; Up, Down, Home, End, Enter selects
   the room, Backspace or J closes the list (J is unbound in
   IMC_ShipManagement), and Page Up, Page Down, Left or Right close it
   and move in the ship view from the room the list is on. Shift+J lists only
   the rooms that need repair (damaged, ruined, or under repair, paused or
   not) and any finished repair or build waiting for Enter: those come
   first, then damaged rooms, then repairs under way, ruined rooms last,
   opening at its top,
   with the same keys; Shift+J or Backspace closes it, and with none
   it says "No rooms need repair". A ruined room opens an action ring (radial menu):
   its centre is read, Up and Down move through its segments, Enter does
   the focused one, Escape closes it. Empty building space opens the
   construction ring; a room in it says how many spaces wide it is and
   whether it fits here, and Enter builds it at the selected space.
   The game's own room keys act on the room you last moved to: E is the
   room's quick action (power on or off, repair, clear debris, or pause
   work); hold F to upgrade it, or hold T to demolish it. The game takes
   repair, clear debris, upgrade and demolish only with the key held, about
   two thirds of a second; power and pause are a tap. Moving to a room
   says the room, its deck and state at once; once the game's info panel
   shows the room (the camera has reached it), it says each action the game
   offers there, with its key and cost, like
   "E: Toggle Power", "Hold E: Repair", "Hold F: Upgrade" or "Enter: Build
   Room" on an empty space. Moving to a room puts the
   mouse pointer on it, and the camera goes to it when it is off screen.
   Press I twice for the room's details as a list: what the game's info
   panel shows when you point at the room (level, energy, crew, and what E
   does there and costs). Up, Down, Home and End move; Backspace closes it.
6. System map: Up and Down through the points of interest, Home and End,
   Enter selects the point in the game, as a click on it does, so the game's
   own detail panel opens and is read (name, system, zone, resources), then
   opens the action list (Scan, Set course, and the panel's third button,
   Inspect, under the game's own name when the game shows it). Inspect opens
   the game's close view of the point, which has no text; Backspace leaves
   it. Shift+Enter on a point, or on a system of the Sector Map, sets
   course to it at once, without the list (outside a conversation or cutscene, where Shift+Enter skips).
   The list keeps its order
   while you move through it (it re-sorts nearest first after 15 seconds
   without a move). Set course says "Under way to", "Halfway to" and
   "Arrived at"; I adds the trip's progress and says "not moving" if the
   ship has stopped short. A point whose events are all over says "done";
   arriving there again opens nothing. Arriving at any other point opens its
   event by itself. When the chosen point is off screen (after story
   scenes, for example), Set course zooms the map out by itself first.
   In Q Trials the way out of a sector is the Leave Sector window, not a
   point on either map: L (the game's own key there) or N's Leave sector
   opens it, Up and Down go through the exits, and Enter takes the selected
   one (the game wants it held; the mod holds it for you). When a goal says to leave the sector, the mod says so the first two times,
   and F1 says it in the ship view and on the maps. In an event at a point of interest, Up and Down
   move through the options; where an option can take a hero (Q Trials),
   the option names the hero the game will send, with that hero's chances
   (since Patch 2.3 the game starts on No hero). Left and Right choose among No hero and the
   heroes free to go, say the hero with its chances and its place in that
   list, and Enter carries the option out with that hero (or says the hero
   is not available, and sends no one, if that hero can no longer go). Locked options take no
   focus; the options say how many are locked, and R reads each locked
   option in full, with what it needs, and R again within 5 seconds reads
   the event's text. In an event with no locked options, R reads the event
   again.
7. Main menu Credits: a list, one heading with its names per item; Escape
   closes it. In the main menu's save window, Enter on Restart Sector or
   Delete Profile opens its confirmation, which is read, with BACK and
   ACCEPT as a list.
8. Tech tree (Science Laboratory, Research): a list of the five tiers, then
   the current category's technologies in tier order, each with its state,
   what it builds on (the lines between fields on screen), and whether the
   game marks it important or as unlocking a feature.
   Each tier names the technologies it opens.
   Past the last category and before the first, Left and Right reach one
   more list: every category's technologies from A to Z, each with its
   category; Enter there opens that technology's panel and keeps you in the
   A to Z list, so Escape and Up and Down go on from the same place.
   Up, Down, Home, End move; Left and Right switch category; Enter opens the
   item's panel, which is read (costs, description, and whether Enter begins
   the research); Escape closes the panel, then the tree. Backspace closes
   the tree when no panel is open (with a panel open it says that Escape
   closes the panel). R repeats the item (the game closes an open panel on R).
9. Overview (N, Overview): Left and Right switch tabs. A tab says its figures when it opens (the Morale tab its totals and current morale, the Combat tab Voyager's combat power); Up and Down read every line, the game's explanations and each room row included.
   Up and Down go through the open tab line by line, one row per item (a
   morale condition with its crew and max morale, a threshold with its
   effects, a combat room with its count and power); Home and End go to the
   ends, and Enter repeats the line. On the Heroes tab, Up and Down choose a
   hero and read their details. Escape closes the Overview.
10. Combat: the game's own keys work (Space pauses and resumes, 1 to 6 use
   the heroes' abilities, Tab changes target, Shift fires a torpedo, Left
   and Right pick a system and Up and Down move energy to it). Enter opens
   Orders (so does the game's E); the order wheel is a list (Up, Down,
   Enter; Back is last). I says each ship's hull as a percentage, the
   order, the torpedoes and whether the battle is paused ("Voyager, hull
   97%. Target: Kazon Carrier, hull 46%. Order: Attack. 4 torpedoes.").
   I twice reads everything: both ships with shields and systems, the
   enemies (a ship that gave up says "surrendered"), the ally, the order,
   torpedoes, abilities, energy and the goal (Casey, 2026-10-28). O reads
   the goal. K reads only the abilities, each with its key and whether it
   is ready, in the order they can be used: ready ones first, then the
   soonest ready, then any in use, then any unavailable ("1, Evasive
   Maneuver, ready. 3, Tactical Analysis, ready. 2, Shield Hacking, ready
   in 13 seconds."), because I twice is long and the arrows in battle are the
   game's energy keys, which end a pause (Casey, 2026-10-29). Target
   changes, abilities turning active or ready (with the key first: "2,
   Shield Hacking ready"), pauses, energy ("Engine 1 of 2, 2 spare"), the
   enemy system you targeted at half health, knocked out ("Kazon Raider,
   Weapons, starboard disabled") and working again, Voyager's own systems
   knocked out and working again, and the game's battle
   messages ("An enemy ship has fled combat, Captain.") are spoken as they
   happen.
11. Away team selection: Enter on a slot chooses or changes its hero while
    a slot is still empty. Once every slot is filled, the game starts the
    mission on Enter wherever you are, so filled slots say "Team complete.
    Enter starts the mission"; Start Mission is also there (End, or Down
    from the last slot). To change a hero then, Backspace on their slot
    empties it ("Tom Paris removed. Away team slot 2 of 3, empty.") and
    Enter on the empty slot chooses again. Up from the first slot goes through the
    mission's recommended skills, each recommended trait and each challenge
    as lines; Up and Down move, Home goes to the first line, and Down from
    the last line or End goes back to the slots.
12. Away mission choices: one list of tasks, each followed by its heroes and
    its Lock In or Confirm. Up and Down move, Home and End go to the first
    and last, and Left and Right, or Page Up and Page Down, jump between
    task lines. A task line says the skill and number it needs, the reward,
    any danger and "Select one or more heroes below" when more than one
    hero can help; a hero line says only that hero's number ("Harry Kim,
    25"), "no Science", or "can't do it, needs Pilot" for a hero the task's
    trait locks out, and "has the Pilot trait" when they have it. Enter
    selects or removes a hero and says the new chance ("Will succeed. 17%
    chance of a critical success", or "Success chance 83%"), with the
    team's total when two or more heroes are on the task. Enter on Confirm
    makes the choice.
