# Check-in

Run by the main session each time the recurring prompt fires (`REFERENCE.md` in the kit, "The check-in and
the context marks"). The same steps every time. Write to the owner only at a milestone or when something
needs them.

1. **The computer.** Run `python3 scripts/machine-state.py` and compare it with the limits written in the
   hand-off file. Change a limit only with the reading that justifies it, and record the change.
2. **Helpers.** Restart any that died, with the same brief. Start the next piece from the could-start
   list, up to the limit, without being asked.
3. **What the owner has.** Read from its source what the owner has in their hands, and what is merged
   but not yet delivered. Never from memory or an earlier note.
4. **The window.** Under about half: nothing. About half: refresh the hand-off file. About three-quarters,
   or no reliable reading: write a current-state section a fresh session could start from.
5. **The hand-off file.** Write it, with the time of this check-in from the clock, and commit it.

## This project's limits
<What a run here cannot do by itself, one line each, so a check-in does not rediscover them: for example
"push is denied: finished work waits on the run's branch", "package hosts are not allowed: no installs",
"a paused check's scheduled result is read here: `<command>`". Delete until there is one.>
