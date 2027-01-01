# Walking the product

For a product with screens. A walk is an agent using the released product the way a person does, to find
what tests cannot see. Copy this page into the repository and name it in `CLAUDE.md`. Walk the screens a release
changed, after the release; walk the whole product at a milestone.
(From one project's practice, December 2026: with thousands of passing tests, each walk there still found
real faults. Not yet tried with this kit.)

## The rules

1. **Press every control,** menus and their rows too, and look at where each one leads. A page that was
   only looked at has not been walked. The exception: a control that deletes, sends, spends money,
   reaches another person or cannot be undone is not pressed. Write it down as "not walked"; it waits
   for the owner, as always.
2. **Walk the released product,** not a test picture with perfect data, and only in an account the
   owner has named for walking: <the account or accounts, or "none yet: ask the owner">. Say which
   version you walked and on what (the device or browser).
3. **Walk as each kind of person this product has:** <signed in, signed out, new with nothing yet, with
   a great deal, on a phone, in a wide window; delete what does not apply>.
4. **Write down everything you change in that account, and put it back.**

## On each page, ask

1. **Little and much.** Does it hold with almost nothing on it, with an ordinary amount, and with a great
   deal?
2. **Late, empty, failed.** What does the person see while it loads, when there is nothing, and when the
   answer fails? Does the page hold still while it fills?
3. **Once.** Is any fact or control there twice? Do two parts of the page disagree, or tell half?
4. **The first week.** Would somebody new know what each word, sign and button does?
5. **Everywhere.** Does a change made here show in every other place that shows the same thing?
6. **Space and evenness.** Is space empty for no reason: a column that ends early, a box around one
   line? Do widths, edges and gaps agree within the page and with the pages beside it?
7. <This product's own questions, added when a walk or the owner finds a kind of fault twice.>

## What happens to a finding

- Group findings by cause before anything is built: there are far fewer causes than findings.
- A finding is recorded and mended through a brief like other work. It is not handed to the owner as
  a list of options: only a choice about what the product is goes to the waiting file.
- A finding is closed only when seen right in the released product.
- Each finding names the check that should have caught it, or says that none could.
