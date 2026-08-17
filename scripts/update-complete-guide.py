"""Bring "Eco-Shop Complete Guide.docx" up to date with the app.

The Word file is the copy the department actually reads, and it carries the
cover page, the logo and the house styling. Rebuilding it from the Markdown
would lose all of that, so this edits the existing document in place instead:
it finds a heading, and inserts new paragraphs before or after it using the
styles already defined in the file (Heading 2, Heading 3, List Bullet, Normal).

Written to be run again safely. Every insertion is keyed to a heading and
skipped if that heading is already there, so running it twice does not produce
two copies of anything.

    python scripts/update-complete-guide.py

The Markdown guide (ECOSHOP-GUIDE.md) remains the fuller reference. This keeps
the Word file honest about the same features.
"""

from __future__ import annotations

import copy
import sys
from pathlib import Path

import docx
from docx.text.paragraph import Paragraph

DOCUMENT = Path(__file__).resolve().parent.parent / "Eco-Shop Complete Guide.docx"


def find(document, text: str, occurrence: int = 1) -> Paragraph | None:
    """The nth paragraph whose text starts with `text`.

    The occurrence matters: "Signing in" and "Buying" are headings in both the
    farmers' part and the customers' part, and a note meant for one of them
    landing in the other is the sort of mistake nobody notices in review.
    """
    seen = 0
    for paragraph in document.paragraphs:
        if paragraph.text.strip().startswith(text):
            seen += 1
            if seen == occurrence:
                return paragraph
    return None


def replace_text(document, old: str, new: str) -> bool:
    """Swap one cover line for another, keeping its styling.

    Only the runs are rewritten, so the paragraph keeps the font, size and
    spacing the cover was designed with.
    """
    for paragraph in document.paragraphs:
        if paragraph.text.strip() != old:
            continue
        if not paragraph.runs:
            continue
        paragraph.runs[0].text = new
        for run in paragraph.runs[1:]:
            run.text = ""
        return True
    return False


def insert_before(anchor: Paragraph, blocks: list[tuple[str, str]]) -> None:
    """Put (style, text) paragraphs immediately before `anchor`, in order."""
    for style, text in blocks:
        new = copy.deepcopy(anchor._p)
        anchor._p.addprevious(new)
        paragraph = Paragraph(new, anchor._parent)
        for run in list(paragraph.runs):
            run._element.getparent().remove(run._element)
        paragraph.style = anchor.part.document.styles[style]
        paragraph.add_run(text)


def add_section(document, *, before: str, heading: str, blocks: list[tuple[str, str]]) -> bool:
    """Insert a section before a known heading. Returns False if already present."""
    if find(document, heading) is not None:
        return False
    anchor = find(document, before)
    if anchor is None:
        raise SystemExit(f"Could not find the heading to insert before: {before!r}")
    insert_before(anchor, blocks)
    return True


def append_to(
    document,
    *,
    after: str,
    blocks: list[tuple[str, str]],
    marker: str,
    occurrence: int = 1,
) -> bool:
    """Add paragraphs at the end of an existing section.

    `marker` is text that only the new content contains, so a second run can
    tell the work has already been done.
    """
    if find(document, marker) is not None:
        return False
    anchor = find(document, after, occurrence)
    if anchor is None:
        raise SystemExit(f"Could not find the heading to add to: {after!r}")

    # Walk to the paragraph before the next heading: that is where this section
    # ends and the new paragraphs belong.
    #
    # Matched on the underlying XML element, not on the Paragraph object:
    # document.paragraphs builds fresh wrappers on every call, so the anchor
    # returned by find() is never the same Python object as the one in this
    # list even though both point at the same paragraph.
    paragraphs = document.paragraphs
    start = next(
        index for index, item in enumerate(paragraphs) if item._p is anchor._p
    )
    end = start + 1
    while end < len(paragraphs) and not paragraphs[end].style.name.startswith("Heading"):
        end += 1

    if end >= len(paragraphs):
        for style, text in blocks:
            document.add_paragraph(text, style=style)
        return True

    insert_before(paragraphs[end], blocks)
    return True


# --- The updates ----------------------------------------------------------

ON_A_PHONE = [
    ("Heading 2", "On a computer or on your phone"),
    (
        "Normal",
        "The dashboard works on both, and everything you can do at the desk you "
        "can do on a phone: approve orders, confirm money, check photos, "
        "download the inventory.",
    ),
    (
        "Normal",
        "On a phone the menu is behind the button at the top left. Tap it to "
        "reach Orders, Approvals, Listings and the rest, then tap anywhere "
        "outside it to close it again. If something is waiting for the Primary "
        "Controller, the number appears on that button as well, so it is "
        "visible without opening the menu.",
    ),
    (
        "Normal",
        "Also on a phone, the long tables become one card per row, with each "
        "figure labelled. Nothing is hidden or shortened; it is the same "
        "information stacked so that it fits the screen without having to pinch "
        "and drag it around. Install it the same way as the app: open the "
        "address in the phone's browser and choose Install app or Add to Home "
        "Screen.",
    ),
]

RECEIVING = [
    ("Heading 3", "Say how each listing can be received"),
    (
        "Normal",
        "Every listing carries three switches, set by you: collect from the "
        "farmer, collect from the Eco-Shop, and delivered to the customer. Tick "
        "any one, any two, or all three. A customer is only offered what you "
        "have ticked, and a listing with none ticked cannot be bought and is "
        "kept out of the shop, because an order for it could not be fulfilled. "
        "You set them when you approve a listing and can change them at any "
        "time from the Receiving column on the Listings page.",
    ),
    (
        "Normal",
        "This exists because availability is not the same for every farmer every "
        "week. A farmer who cannot get to town can still sell if buyers come to "
        "the farm. Some office stock has to be collected. Most produce allows "
        "more than one.",
    ),
    (
        "List Bullet",
        "Collecting is never charged. Nobody is travelling for the customer, so "
        "there is no delivery charge and the pincode does not have to be one you "
        "deliver to. Somebody outside your delivery areas can still collect.",
    ),
    (
        "List Bullet",
        "Only delivery is charged. The department's own stock is charged by the "
        "customer's pincode. A farmer's produce is charged by how far that "
        "farmer is from the customer.",
    ),
    (
        "Normal",
        "A customer choosing to collect from the farmer is given that farmer's "
        "address and mobile number, but only once you approve the order. Tell "
        "your farmers before you tick that box for them.",
    ),
    (
        "Normal",
        "When produce is being collected, mark it Ready to collect when it "
        "actually is, then Handed over when the customer takes it. The farmer "
        "does this from their phone for farm collections; you do it from the "
        "Orders page for office collections. Without that step a customer has no "
        "way of knowing whether the journey is worth making.",
    ),
]

DELETING = [
    ("Heading 3", "Removing listings and catalogue items"),
    (
        "Normal",
        "On the Listings page, Delete removes produce a farmer entered by "
        "mistake. It disappears completely, unlike Pull, which keeps it on the "
        "record and only takes it out of the shop. A listing that has ever been "
        "bought cannot be deleted by anyone: it is part of a real order and of "
        "the money record, and removing it would leave a hole in the payout "
        "sheet that nobody could explain. Pull those instead.",
    ),
    (
        "Normal",
        "On the Catalogue page, Edit corrects an item's English name, Malayalam "
        "name, section or unit. That name appears on every listing and on every "
        "past order of it, so a rename changes what those orders look like they "
        "were for. Remove takes an item out of use: one nobody has ever listed "
        "is deleted, and one that has been listed is hidden instead, so past "
        "orders still say what they were for.",
    ),
    (
        "Normal",
        "All of these need the Primary Controller, and a farmer's details are "
        "the same. Changing a farmer's mobile number changes how they sign in: "
        "they are signed out of their phone straight away and the old number "
        "stops working, so ring them and tell them the new number before saving "
        "it.",
    ),
]

FARMER_TABS = [
    ("Heading 2", "Finding your own listings"),
    (
        "Normal",
        "Listings has two tabs. On sale and waiting is today's work. Refused and "
        "withdrawn holds the ones the office turned down or took off sale, kept "
        "so you can see what happened, but out of the way. Type in the search "
        "box to find one by name.",
    ),
]

SEARCHING = [
    (
        "Normal",
        "Every list worth searching now has a search box that filters as you "
        "type: listings, farmers, customers, delivery areas, the shop, and a "
        "farmer's own produce and deliveries. Every word has to appear "
        "somewhere in the row, in any field, so typing a farmer's name and an "
        "item finds that farmer's item. Malayalam names are searched too.",
    ),
]

INVENTORY = [
    ("Heading 3", "See the stock, and put it into Excel"),
    (
        "Normal",
        "Inventory page. Everything on sale right now, gathered by item rather "
        "than by listing: the total stock of each item, how many people are "
        "selling it, the unit it is sold in, the average price it is listed at, "
        "and the average price it has actually sold for. Under each item is the "
        "list of who is holding that stock and at what price. Search by item "
        "name or farmer name to narrow the page down.",
    ),
    (
        "Normal",
        "The Download Excel button saves the whole inventory as a spreadsheet, "
        "for filing and for working on. It always saves everything, not only "
        "what the search is showing. The file is named for the day it was "
        "taken, for example eco-shop-inventory-2026-08-16.xlsx, so a folder of "
        "them sorts into order by itself.",
    ),
    ("Normal", "The file has two sheets:"),
    (
        "List Bullet",
        "Stock by item: one row per item, for what the department is holding "
        "overall.",
    ),
    (
        "List Bullet",
        "Stock by seller: one row per listing, for who is holding it and at "
        "what price.",
    ),
    (
        "Normal",
        "Both sheets are ordinary Excel tables. The headings are on row 1, the "
        "data starts on row 2, the headings stay on screen as you scroll, and "
        "every column has a filter arrow, so you can sort by stock, filter to "
        "one farmer, or build a pivot table without tidying anything up first.",
    ),
    (
        "Normal",
        "Stock figures and prices are stored as numbers, not as text, so Excel "
        "adds them up correctly. Select any column of figures and Excel shows "
        "the total along the bottom of the window.",
    ),
    ("Normal", "Two things are deliberately left out:"),
    (
        "List Bullet",
        "There is no total row. Stock is counted in kilogrammes, bundles and "
        "numbers all in the same column, so a total at the bottom would be a "
        "meaningless figure that looks official. Select the cells you actually "
        "want to add instead.",
    ),
    (
        "List Bullet",
        "An item nobody has bought yet has an empty average sold price. It is "
        "left blank rather than filled with a zero, because a zero would drag "
        "down any average you calculate from that column.",
    ),
    (
        "Normal",
        "The Malayalam name of each item is in its own column, next to the "
        "English one.",
    ),
]

APPROVALS = [
    ("Heading 3", "Changes only the Primary Controller can allow"),
    (
        "Normal",
        "A few changes cannot be taken back, so one person is answerable for "
        "them: writing an order off, undoing a delivery, removing a farmer, "
        "removing a delivery pincode, changing a pincode's delivery charges, "
        "and adding, changing or removing a distance charge.",
    ),
    (
        "Normal",
        "A Secondary Controller can still press these buttons. Instead of "
        "happening, the change is sent to the Primary Controller and the page "
        "says so. Nothing changes until it is allowed.",
    ),
    (
        "Normal",
        "The Approvals page is where those requests wait, and the number beside "
        "it in the menu is how many. The Primary Controller sees each request "
        "with the reason given and can Allow it, which carries it out straight "
        "away, or Refuse it, which changes nothing. Everyone else sees what "
        "they asked for and what became of it, and can withdraw a request of "
        "their own while it is still waiting. Decided requests stay on the "
        "list, so it doubles as the record of who asked and who agreed.",
    ),
    ("Heading 3", "Correcting a delivery that never happened"),
    (
        "Normal",
        "On the Orders page, a seller's line that reads Delivered carries an "
        "Undo delivery link. Use it when the produce did not actually reach the "
        "customer: the delivery goes back to pending and shows on the seller's "
        "list again as work still to do. The produce count is left alone, "
        "because it is still set aside for that order.",
    ),
    (
        "Normal",
        "An order can be written off even after it was delivered and the money "
        "confirmed. If the order should not stand at all, undo the delivery "
        "first and then write the order off: in that order the produce goes "
        "back on sale, because as far as the system is concerned it never left "
        "the farmer. Money already confirmed is marked Refunded, which is a "
        "note telling the office it owes that money back. Nothing moves it "
        "automatically.",
    ),
]

PAYOUTS = [
    (
        "Normal",
        "The Payouts tab shows three figures for each farmer: what they have "
        "Earned since the beginning, what has Already been paid, and what is "
        "Outstanding today. These are for all time and the dates at the top of "
        "the page do not change them, because the question being answered is "
        "what the department owes this person now.",
    ),
    (
        "Normal",
        "When you pay a farmer, press Record payment and fill in the amount, "
        "the day they were actually paid, and how. Their outstanding amount "
        "drops by that much. Part payments are fine. Write it down only after "
        "the farmer has the money: this is a record of what happened, and "
        "nothing here sends any money.",
    ),
    (
        "Normal",
        "A payment record cannot be edited. If one is wrong, open Payments for "
        "that farmer and cancel it with a reason. The wrong entry stays visible "
        "with the cancellation beside it, and only the Primary Controller can "
        "allow a cancellation.",
    ),
]

CONTROLLERS = [
    (
        "Normal",
        "Use Make Primary and Make Secondary to change who is answerable. Keep "
        "at least two Primary Controllers: only they can allow a write-off, a "
        "delivery correction, a farmer or pincode removal, or a charge change, "
        "and with only one, all of that stops the day they are away. Eco-Shop "
        "will not let you step down or switch off the last Primary Controller, "
        "because after that nobody could appoint a replacement.",
    ),
]

FARMER_REMOVAL = [
    (
        "Normal",
        "Removing a farmer needs the Primary Controller. When it happens the "
        "farmer is signed out of their phone and all their produce is taken off "
        "sale, so nobody can buy from someone who can no longer deliver. "
        "Activating them again does not put the produce back: relist what is "
        "really available.",
    ),
]

CUSTOMER_CANCEL = [
    (
        "Normal",
        "While an order is still waiting for the office, Purchases shows a "
        "Cancel this order button. Nothing has been picked or packed yet, so "
        "cancelling costs nobody anything and puts the produce straight back on "
        "sale. Once the office has sent the order to the seller the button "
        "disappears, because the farmer may already be preparing it. Ring the "
        "office instead.",
    ),
]

SHARED_PHONE = [
    (
        "Normal",
        "On your own phone you stay signed in and do not have to type the "
        "password again. On somebody else's phone, tick This phone is not mine "
        "before you sign in: you will be signed out again after a few hours "
        "instead of staying signed in for a month. Still use Sign out in "
        "Account before you hand the phone back. Anyone left signed in as you "
        "can see your orders and place new ones in your name.",
    ),
]

CHECKOUT_TOTAL = [
    (
        "Normal",
        "Total to pay is the whole amount, delivery included, and that is what "
        "the deliverer will ask for. If the basket has produce from more than "
        "one seller, each one makes their own trip and each trip is charged "
        "separately; the total already adds them up.",
    ),
]

# The same point, for the customers' part. Worded differently on purpose: the
# two blocks need markers that cannot be mistaken for one another, or a second
# run of this script would think the work was already done.
CUSTOMER_CHECKOUT_TOTAL = [
    (
        "Normal",
        "The Total to pay shown at checkout includes delivery, and it is the "
        "amount the deliverer will ask for at the door. Where a basket holds "
        "produce from more than one seller, each seller makes their own trip "
        "and is charged for it; those are already added into the total.",
    ),
]

CUSTOMER_SHARED_PHONE = [
    (
        "Normal",
        "Using somebody else's phone? Tick This phone is not mine when you sign "
        "in and you will be signed out again after a few hours, instead of "
        "staying signed in for a month. Even then, use Sign out in Account "
        "before giving the phone back: anyone left signed in as you can see "
        "your orders and place new ones in your name.",
    ),
]


def main() -> int:
    if not DOCUMENT.exists():
        raise SystemExit(f"Not found: {DOCUMENT}")

    document = docx.Document(str(DOCUMENT))
    changes = []

    if add_section(
        document,
        before="Your day, in order",
        heading="On a computer or on your phone",
        blocks=ON_A_PHONE,
    ):
        changes.append("using the dashboard on a phone")

    if add_section(
        document,
        before="Set the department UPI",
        heading="Say how each listing can be received",
        blocks=RECEIVING,
    ):
        changes.append("per-listing delivery options")

    if add_section(
        document,
        before="Set the department UPI",
        heading="Removing listings and catalogue items",
        blocks=DELETING,
    ):
        changes.append("deleting listings and catalogue items")

    if append_to(
        document,
        after="On a computer or on your phone",
        blocks=SEARCHING,
        marker="Every list worth searching now has a search box",
    ):
        changes.append("the search boxes")

    if add_section(
        document,
        before="See the money",
        heading="See the stock, and put it into Excel",
        blocks=INVENTORY,
    ):
        changes.append("inventory and the Excel download")

    if add_section(
        document,
        before="Manage farmers",
        heading="Changes only the Primary Controller can allow",
        blocks=APPROVALS,
    ):
        changes.append("approvals and delivery corrections")

    if append_to(
        document,
        after="Manage farmers",
        blocks=FARMER_REMOVAL,
        marker="Removing a farmer needs the Primary Controller",
    ):
        changes.append("what removing a farmer does")

    if append_to(
        document,
        after="Manage office logins",
        blocks=CONTROLLERS,
        marker="Use Make Primary and Make Secondary",
    ):
        changes.append("changing who is Primary")

    if append_to(
        document,
        after="Reports",
        blocks=PAYOUTS,
        marker="The Payouts tab shows three figures",
    ):
        changes.append("recording farmer payouts")

    if append_to(
        document,
        after="What happens after you order",
        blocks=CUSTOMER_CANCEL,
        marker="While an order is still waiting for the office",
    ):
        changes.append("customers cancelling an order")

    if append_to(
        document,
        after="Signing in",
        blocks=SHARED_PHONE,
        marker="On your own phone you stay signed in",
    ):
        changes.append("signing in on a shared phone")

    # "Buying" is a heading in both the farmers' part and the customers' part,
    # and both of them check out, so both are told what the total means.
    if append_to(
        document,
        after="Buying",
        blocks=CHECKOUT_TOTAL,
        marker="Total to pay is the whole amount",
        occurrence=1,
    ):
        changes.append("the checkout total, for farmers")

    if append_to(
        document,
        after="Buying",
        blocks=CUSTOMER_CHECKOUT_TOTAL,
        marker="The Total to pay shown at checkout",
        occurrence=2,
    ):
        changes.append("the checkout total, for customers")

    if append_to(
        document,
        after="Creating an account",
        blocks=CUSTOMER_SHARED_PHONE,
        marker="Using somebody else's phone?",
    ):
        changes.append("shared phones, for customers")

    if add_section(
        document,
        before="When you have an order",
        heading="Finding your own listings",
        blocks=FARMER_TABS,
    ):
        changes.append("the farmer's listing tabs")

    # The cover carried the old name; the app now says C/o everywhere. Renamed
    # in place rather than inserted, so there is no anchor to pick wrongly.
    if replace_text(
        document,
        "Makkaraparamba Eco Shop",
        "C/o Makkaraparamba Agricultural Office",
    ):
        changes.append("the office name on the cover")

    if not changes:
        print("Already up to date. Nothing changed.")
        return 0

    document.save(str(DOCUMENT))
    print(f"Updated {DOCUMENT.name}:")
    for change in changes:
        print(f"  - {change}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
