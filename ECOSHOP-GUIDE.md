# Eco-Shop: The Complete Guide

**Eco-Shop**
C/o Makkaraparamba Agricultural Office
Department of Agriculture Development and Farmers' Welfare

Built by GymBuddy India (Sanin Nisar Fahad)

---

This is the full guide to Eco-Shop: what it is, how it works, and exactly what
each of the three kinds of people using it can do. Read Part 1 first, then the
part that applies to you.

- **Part 1: How Eco-Shop works.** Everyone should read this. It is short.
- **Part 2: The office.** For controllers running Eco-Shop from the dashboard.
- **Part 3: Farmers.** What a seller can do, and what the office does for them.
- **Part 4: Customers.** What a buyer sees and does.
- **Part 5: Money.** How every rupee moves, and who is owed what.
- **Part 6: Delivery charges.** Including the distance system for farmers.
- **Part 7: Setting up and looking after it.** Technical, for whoever maintains it.

Web address: **https://www.ecoshopkerala.com**

---

# Part 1: How Eco-Shop works

## The one idea to understand

Eco-Shop is a shop that the agricultural office runs on behalf of its farmers.
Farmers offer produce, customers buy it, and **the office sits in the middle of
every transaction**. Nothing reaches a customer that the office has not priced,
and no farmer is given work the office has not approved.

That is not a technical detail. It is the whole design. If you remember one
thing, remember that the office is in control at every step.

## The three pieces

1. **The app.** One app, used by both customers and farmers. It shows different
   screens depending on who signs in.
2. **The dashboard.** A website the office staff use from any computer or phone
   browser. This is where the department does its work.
3. **The server.** Holds everything. Both of the above talk to it.

All three are the same system at the same web address. Installing the app is
just adding that website to a phone's home screen (see Part 4).

## Your data lives on the server, never only on a phone

Every product, order, price, photo and rupee is recorded on the server. A phone
holds nothing important except the login. So:

- A lost, broken or wiped phone loses no data.
- Two staff looking at the dashboard see the same live information.
- Reinstalling and signing in again brings everything back.
- Backing up the server database (Part 7) backs up everything.

## The three kinds of account

| Role | Who | What they do |
|---|---|---|
| **Controller** | Office staff | Run everything: prices, approvals, orders, money |
| **Farmer** | Local sellers | List produce, deliver their orders, and buy like anyone else |
| **Customer** | The public | Buy produce |

There are two levels of controller. A **Primary Controller** can do everything
including creating and removing other office logins. A **Secondary Controller**
does all the day-to-day work but cannot manage office logins. Keep the number
of Primary Controllers small.

Roles do not overlap, with one deliberate exception: **a farmer can also buy**,
because a farmer is a resident of the village before they are a seller. A
controller cannot buy, on purpose, because the office approves orders and
handles the money, and the same person should not be on both sides of that.

## The life of an order, start to finish

This is the single most important sequence in Eco-Shop.

1. **A farmer lists produce** in the app, with a photo and a suggested price.
   Nobody can see or buy it yet.
2. **The office checks and prices it.** A controller opens the listing, sets
   the real selling price, and approves it. Only now does it appear in the shop.
3. **A customer buys it.** They add it to their basket and place the order.
4. **The order goes to the office, not to the farmer.** The farmer is told
   nothing yet. The order sits waiting for approval.
5. **The office approves the order.** Typically the controller phones the
   farmer first to check the produce really is available.
6. **Now the farmer is told.** They get a notification and the order appears in
   their Deliver list. This is the first they hear of it.
7. **The farmer delivers it** and marks it delivered in the app.
8. **The customer pays** in cash, or by scanning the department's UPI QR code.
   Either way the money goes to the department.
9. **The office confirms the payment**, which writes it into the money ledger.
10. **The office pays the farmer their share** (90% by default) from the
    payout sheet.

Steps 4 to 6 are the part people find surprising, so it is worth saying plainly:
**a farmer never learns about an order until the office releases it to them.**
That gap exists so the office can ring the farmer, confirm the produce is
actually there, and stop a bad order before it becomes anyone's problem.

---

# Part 2: The office (controllers)

Everything here happens in the dashboard at **https://www.ecoshopkerala.com**.
Sign in with your mobile number and password. There is no username.

## On a computer or on your phone

The dashboard works on both, and everything you can do at the desk you can do on
a phone: approve orders, confirm money, check photos, download the inventory.

On a phone the menu is behind the **☰** button at the top left. Tap it to reach
Orders, Approvals, Listings and the rest, then tap anywhere outside it to close
it again. If something is waiting for the Primary Controller, the number appears
on that button as well, so it is visible without opening the menu.

Also on a phone, the long tables become one card per row, with each figure
labelled. Nothing is hidden or shortened; it is the same information stacked so
it fits the screen without having to pinch and drag it around.

Install it the same way as the app: open the address in the phone's browser and
choose **Install app** or **Add to Home Screen**.

## Your day, in order

Do these in this order each morning. The first one matters most.

### 1. Approve new orders

**Orders** page. Any order waiting shows in a banner at the top and under the
"Waiting for approval" filter.

For each one:

1. Look at what was ordered and from whom.
2. **Phone the farmer** and check the produce is available.
3. Click **Approve order**.

Approving is what tells the farmer. Until you approve, they know nothing. The
system records who approved each order and when, and refuses a second approval
so the record of who vetted it cannot be rewritten.

If an order is a mistake, a prank or otherwise not real, use **Not a real
order** instead and give a reason. Writing it off keeps the record but takes it
out of every money report. Orders are never deleted, because a gap in the
numbering is something nobody can account for later.

You can write an order off even after it has been delivered and the money
confirmed. That is deliberate: sometimes an order is marked delivered when it
was not, usually because of a phone call about the wrong order. See "Correcting
a delivery" below.

### Correcting a delivery that never happened

On the **Orders** page, a seller's line that reads "Delivered" carries an **Undo
delivery** link. Use it when the produce did not actually reach the customer.
The delivery goes back to pending, so it shows on the seller's list again as
work still to do. The produce count is left alone, because it is still set aside
for that order.

If the order should not stand at all, undo the delivery first and then write the
order off. Doing it in that order puts the produce back on sale, because as far
as the system is concerned it never left the farmer.

If money had already been confirmed on an order you write off, Eco-Shop marks
that money **Refunded**. That is a note for you, not an action: the office still
has to hand the cash back itself. The ledger rows stay where they are, because
the ledger is never edited; they simply stop counting in the reports and in the
farmers' payout sheet.

### What only the Primary Controller can allow

A few changes cannot be taken back, so one person is answerable for them:

- writing an order off,
- undoing a delivery,
- removing a farmer,
- removing a delivery pincode,
- changing a pincode's delivery charges,
- adding, changing or removing a distance charge.

A Secondary Controller can still press these buttons. Instead of happening, the
change is sent to the Primary Controller, and the page says so. Nothing changes
until it is allowed.

The **Approvals** page is where those requests sit. The count beside it in the
menu is how many are waiting.

- The **Primary Controller** sees each request with the reason given, and can
  **Allow** it (which carries it out straight away) or **Refuse** it (which
  changes nothing).
- Everyone else sees what they asked for and what became of it. A request you
  made yourself can be withdrawn while it is still waiting.

Decided requests stay on the list under "Already decided", so the office can
always show who asked for a change and who allowed it.

### 2. Approve produce and set prices

**Listings** page. New produce from farmers arrives as "Pending".

Open a listing and you can:

- Set the **selling price**. The farmer only ever *suggests* a price; the price
  customers pay is yours alone to set. The system does not let a farmer set it.
- **Approve** it, which puts it on sale.
- **Pull** it from sale later. This is a soft delist: the record is kept.

The page shows you what similar produce has actually sold for, to help you price.

### 3. Check photos

**Photo checks** page. When a farmer adds a photo to a listing that is already
on sale, the photo waits for you before customers see it. Approve or remove it.
Photos on a listing that is not yet live are reviewed together with the listing.

### 4. Confirm payments

**Orders** page. After a delivery, record what was collected:

- **Cash collected**, for cash on delivery.
- **Confirm payment**, once the money is actually with the department.

This is what writes the sale into the money ledger and makes the farmer's share
payable. Until you confirm, nothing is owed to anyone.

## The rest of what you can do

### List produce for a farmer who cannot use the app

**Listings**, then add a listing and choose to list **on behalf of** a farmer.
The produce is recorded as theirs, so they are paid for it, but it is marked as
entered by you. Because a controller is the pricing authority, produce you enter
goes on sale immediately at the price you set.

### Sell the department's own stock

Add a listing marked as **department stock**. It goes on sale immediately at
your price and is not attributed to any farmer, so no farmer share is owed on it.

### Manage farmers

**Farmers** page.

- **Search**: type any part of a name, mobile number or pickup place. The list
  narrows as you type.
- **Add a farmer**: name, mobile number, and a password you choose for them.
  Tell them both. They sign in with the mobile number, not a username.
- **Edit**: name, mobile number and pickup address. The pickup address decides
  the delivery charge on what they sell (Part 6), so set it for every farmer.
  Only the Primary Controller can allow a change.

  **Changing a mobile number changes how that farmer signs in.** They are
  signed out of their phone straight away and the old number stops working.
  Ring them and tell them the new number before you save it, or they are locked
  out with no way to ask.
- **Deactivate**: a farmer is never deleted, only deactivated, so their past
  listings and orders survive. Only the Primary Controller can allow this. When
  it happens the farmer is signed out of their phone and all their produce is
  taken off sale, so nobody can buy from someone who can no longer deliver.
  Activating them again does not put the produce back: relist what is really
  available, which is the honest answer after any gap.
- **Reset password**: if they forget it.

### Manage customers

**Customers** page. Search, reset a password, and mark an account as a **test
account**. Orders from a test account are excluded from every money report, so
the office can try the app without moving a rupee in the accounts.

### Manage office logins

**Controllers** page. Primary Controllers only. Add and remove office staff, and
change who is Primary with **Make Primary** or **Make Secondary**.

**Keep at least two Primary Controllers.** Only a Primary Controller can allow a
write-off, a delivery correction, a farmer or pincode removal, or a charge
change. With only one, all of that stops the day they are on leave.

Eco-Shop will not let you step down or switch off the last Primary Controller,
because after that nobody could appoint a replacement. Make somebody else
Primary first, then step down.

### Set your delivery areas

**Delivery areas** page. Customers can only have an order delivered to a pincode
on this list. For each pincode you set:

- **Minimum order for free delivery**, and the **charge** that applies below it.
- **Where the pincode is** (latitude and longitude), used to price farmers'
  produce by distance. See Part 6.

Adding a pincode, renaming it, correcting its location and pausing deliveries
are immediate. Changing its charges, and removing the pincode altogether, need
the Primary Controller.

### Set the distance charges

**Distance charges** page. The table of what delivery costs over a given
distance, for produce sold by farmers. See Part 6.

Every change here changes what a customer pays, so all of them need the Primary
Controller.

### Say how each listing can be received

Every listing carries three switches, set by you, and a customer is only offered
what you have ticked:

| Option | What it means |
|---|---|
| Collect from the farmer | The customer goes to the farm |
| Collect from the Eco-Shop | The customer comes to the office |
| Delivered to the customer | Brought to their address |

Tick any one, any two, or all three. **A listing with none ticked cannot be
bought and is kept out of the shop**, because an order for it could not be
fulfilled. You set them when you approve a listing, and you can change them at
any time from the **Receiving** column on the Listings page.

This exists because availability is not the same for every farmer every week. A
farmer who cannot get to town can still sell if buyers come to the farm. Some
office stock has to be collected. Most produce allows more than one.

Two things follow from it:

- **Collecting is never charged.** Nobody is travelling for the customer, so
  there is no delivery charge and the pincode does not have to be one you
  deliver to. Somebody outside your delivery areas can still collect.
- **Only delivery is charged.** The department's own stock is charged by the
  customer's pincode. A farmer's produce is charged by how far that farmer is
  from the customer. See Part 6.

A customer choosing "collect from the farmer" is given that farmer's address and
mobile number, **but only once you approve the order**. Tell your farmers before
you tick that box for them.

When produce is being collected, mark it **Ready to collect** when it is
actually there, then **Handed over** when the customer takes it. The farmer does
this from their phone for farm collections; you do it from the Orders page for
office collections. Without that step a customer has no way of knowing whether
the journey is worth making.

### Remove a listing entered by mistake

**Listings** page, **Delete**. For produce a farmer entered twice, or against
the wrong item. It disappears completely, unlike **Pull**, which keeps it on the
record and only takes it out of the shop.

**A listing that has ever been bought cannot be deleted**, by anyone. It is part
of a real order and of the money record, and removing it would leave a hole in
the payout sheet that nobody could explain. Pull those instead.

Only the Primary Controller can allow a deletion.

### Change or remove a catalogue item

**Catalogue** page.

- **Edit** corrects the English name, the Malayalam name, the section or the
  unit. The name appears on every listing and on every past order of that item,
  so a rename changes what those orders look like they were for.
- **Remove** takes it out of use. An item nobody has ever listed is deleted. One
  that has been listed is **hidden** instead: farmers can no longer list it, and
  past orders still say what they were for.

Both need the Primary Controller.

### Set the department UPI

**Settings**. The UPI ID the department is paid into. Farmers' phones show this
as a QR code at delivery. If it is not set, deliverers cannot show a QR and only
cash can be collected.

### See the stock, and put it into Excel

**Inventory** page. Everything on sale right now, gathered by item rather than
by listing: the total stock of each item, how many people are selling it, the
unit it is sold in, the average price it is listed at, and the average price it
has actually sold for. Under each item is the list of who is holding that stock
and at what price.

Search by item name or farmer name to narrow the page down.

#### Download Excel

The **Download Excel** button saves the whole inventory as a spreadsheet, for
filing and for working on. It always saves everything, not only what the search
is showing.

The file is named for the day it was taken, for example
`eco-shop-inventory-2026-08-16.xlsx`, so a folder of them sorts into order by
itself and nobody has to open one to find out when it was made.

Inside are two sheets:

| Sheet | One row per | Use it for |
|---|---|---|
| Stock by item | Item | What the department is holding overall |
| Stock by seller | Listing | Who is holding it, and at what price |

Both sheets are ordinary Excel tables: the headings are on row 1, the data
starts on row 2, the headings stay on screen as you scroll, and every column has
a filter arrow. So you can sort by stock, filter to one farmer, or build a pivot
table without tidying anything up first.

Stock figures and prices are stored as **numbers**, not as text, so Excel adds
them up correctly. Select any column of figures and Excel shows the total along
the bottom of the window.

Two things are deliberately left out:

- **There is no total row.** Stock is counted in kilogrammes, bundles and
  numbers all in the same column, so a total at the bottom would be a
  meaningless figure that looks official. Select the cells you actually want to
  add instead.
- **An item nobody has bought yet has an empty "average sold price".** It is
  left blank rather than filled with a zero, because a zero would drag down any
  average you calculate from that column.

The Malayalam name of each item is in its own column, next to the English one.

### See the money

**Reports** page. Total sales, what each farmer is owed, what they have already
been paid, and the payout sheet. See Part 5.

---

# Part 3: Farmers (sellers)

A farmer uses the same app as a customer. Signing in shows five tabs, because a
farmer both sells and buys.

| Tab | What it is |
|---|---|
| **Shop** | Buy produce, like any customer |
| **Cart** | Your basket |
| **Purchases** | Things you have bought |
| **Listings** | Produce you are selling |
| **Deliver** | Orders you have to deliver |

The two that matter for selling are **Listings** and **Deliver**. Note they are
named differently on purpose: "Deliver" is work you owe someone, "Purchases" is
what you bought. They are never the same list.

## Signing in

Mobile number and password, both given to you by the office. There is no
username, and you cannot register yourself as a farmer. If you forget the
password, the office resets it.

**On your own phone**, you stay signed in and do not have to type the password
again.

**On somebody else's phone**, tick **This phone is not mine** before you sign
in. You will be signed out again after a few hours instead of staying signed in
for a month. Still use **Sign out** in Account before you hand the phone back:
that is the sure way. Anyone left signed in as you can see your orders and place
new ones in your name.

## Listing produce

**Listings**, then add. Choose the item, the unit, how much you have, and the
price you would like. Add a photo.

Then it waits. **The office sets the real price and approves it.** Your price is
a suggestion, and it is normal for the office to change it. Until they approve,
nothing is on sale and no customer can see it.

You can only list in the categories farmers are allowed to sell in.

## Finding your own listings

**Listings** has two tabs. **On sale and waiting** is today's work. **Refused and
withdrawn** holds the ones the office turned down or took off sale, kept so you
can see what happened, but out of the way. Type in the search box to find one by
name.

## When you have an order

You will get a notification saying you have a new order. It tells you what to
prepare, not what the order came to, because the total may include other
farmers' produce and that is not your business.

Each order says how it reaches the customer:

- **Delivered**: press **Start delivery** when you set off, then **Mark
  delivered** when it is handed over.
- **Collected from you**: keep it aside, press **Ready to collect** when it
  actually is, then **Handed over** when they come. The customer is given your
  address and mobile number for these, so expect a call.

The office decides which of these applies to each of your listings. If you
cannot get out to deliver this week, ring them and they will set your produce to
collection only rather than taking it off sale.

The order appears in **Deliver**. It shows you the customer's name, phone number
and address: enough to deliver, and nothing more.

Collect the money at delivery, either cash or by showing the department's UPI QR
code from the app, then mark it delivered.

**The money you collect belongs to the department**, including UPI payments,
which go to the department's UPI ID and not yours. The office pays you your
share afterwards. See Part 5.

## Buying

You shop exactly like a customer, with one rule: **you cannot buy your own
produce.** It is hidden from your Shop and refused at checkout. Buying from
yourself would mean paying the department and being paid most of it back for
goods that never moved, which would leave an entry in the payout sheet that
nobody could explain.

You can buy from other farmers and from the department freely.

---

# Part 4: Customers

## Installing it

Open **https://www.ecoshopkerala.com** on the phone. A green box offers to
install it. Tap **Install**.

It then behaves like an app: an icon on the home screen, opens full screen, and
you stay signed in. This works on **both Android and iPhone**. On iPhone, if no
box appears, use the browser's Share button then **Add to Home Screen**.

There is nothing to download from any app store.

## Creating an account

Tap **Create an account**. You need a mobile number, a name and a password. No
OTP, no email.

**On somebody else's phone**, tick **This phone is not mine** when you sign in.
You will be signed out after a few hours instead of staying signed in for a
month. Even so, use **Sign out** in Account before giving the phone back: anyone
left signed in as you can see your orders and place new ones in your name.

## Buying

1. **Shop** shows the produce, grouped into sections.
2. Tap an item to see the price, who is selling it and the photos.
3. Add what you want to the **Cart**.
4. In the cart, choose **how you want each item**: collected from the farmer,
   collected from the Eco-Shop, or delivered. Each item offers only what the
   office has arranged for it, and an item with only one way shows it rather
   than asking. Different items in one basket can be different, so you can
   collect one thing from a farm and have another delivered.
5. **Checkout**: choose your address and how you will pay.
6. Place the order.

**Search the shop** by typing at the top of the Shop screen. It looks across
every section at once and matches the Malayalam name too, so you do not have to
know which section a thing lives in.

**Total to pay is the whole amount, delivery included.** That is what the
deliverer will ask for. If your basket has produce from more than one seller,
each one makes their own trip and each trip is charged separately; the total
already adds them up.

**Collecting is always free.** Nothing is charged for an item you fetch
yourself, from a farm or from the office, and you can collect even if you live
outside the areas the office delivers to.

## What happens after you order

Your order goes to the agricultural office first. They check it, often ring the
seller, and then release it. Only then does the seller start preparing it. This
is why an order does not move the instant you place it.

**Purchases** shows your orders and their progress, broken down by seller, with
how each part is reaching you.

For anything you are collecting from a farmer, the farmer's address and mobile
number appear on the order **once the office has approved it**. Ring before you
travel. For anything collected from the Eco-Shop, wait until it says **Ready to
collect** so you are not making a wasted journey.

### Cancelling an order

While an order is still waiting for the office, **Purchases** shows a **Cancel
this order** button. Nothing has been picked or packed yet, so cancelling costs
nobody anything and puts the produce straight back on sale.

Once the office has sent the order to the seller that button disappears, because
the farmer may already be preparing it. Ring the office instead.

## Paying

- **Cash on delivery.**
- **UPI on delivery**: the person delivering shows a QR code. It is the
  **department's** QR, not the farmer's.

Online payment before delivery is not available yet.

## Delivery

You can only have an order delivered to a pincode the department serves. If your
pincode is not on the list, checkout will say so.

You can also choose to **collect it yourself**, in which case there is no
delivery charge and no minimum order, because nobody is travelling for you.

Delivery charges are explained in Part 6. If your basket has produce from a
farmer, the exact charge is shown on your order once it is placed, because it
depends on how far that farmer is from you.

---

# Part 5: How the money works

## The one rule

**All customer money goes to the department first.** Cash, UPI at delivery, and
online payment later: all of it. A farmer who collects cash or a UPI payment is
collecting it *on behalf of the department*, not for themselves.

The department then pays each farmer their share. The default share is **90% to
the farmer, 10% to the department**.

The UPI QR shown at delivery is the department's UPI ID, which is why a farmer
never needs to give a customer their own.

## The sequence

1. Customer pays at delivery (or the department collects it).
2. A controller **confirms the payment** in the dashboard.
3. That writes the sale into the **ledger**, and the farmer's share becomes
   payable.
4. The office pays farmers from the **payout sheet** on the Reports page.

Nothing is owed until step 2. Confirming payment is the moment a delivery
becomes money.

## Reports

The **Reports** page shows total sales, the department's share, what each farmer
is owed, and a payout sheet you can export.

Two things are deliberately kept out of every report: **voided orders** and
orders from **test accounts**. So trying the app out never moves a rupee in the
department's accounts.

### Paying a farmer, and writing it down

The **Payouts** tab shows three figures for each farmer:

| Column | What it means |
|---|---|
| Earned | Their share of every sale, since the beginning |
| Already paid | Every payment the office has recorded here |
| Outstanding | What they are owed today |

**These three are for all time. The dates at the top of the page do not change
them.** That is deliberate: the dates answer "what happened in March", and this
answers "what do we owe this person now", which is the question you are holding
cash to settle.

When you pay a farmer, press **Record payment** and fill in the amount, the day
they were actually paid, and how (cash, UPI or bank). Their outstanding amount
drops by that much. Part payments are fine; the rest stays outstanding.

Two things to know:

- **Write it down only after the farmer has the money.** This is a record of
  what happened. Nothing here sends any money.
- **A payment record cannot be edited.** If one is written down wrongly, open
  **Payments** for that farmer and cancel it, giving the reason. The wrong entry
  stays visible with the cancellation beside it, because a payment that appeared
  in the record and then vanished is exactly what an audit asks about. Only the
  Primary Controller can allow a cancellation.

If a farmer shows as **Overpaid**, more has been recorded as paid than they have
earned. Usually somebody entered a payment twice. Check the Payments list.

---

# Part 6: Delivery charges

There are two systems, because there are two kinds of seller.

## For the department's own stock

Priced **per pincode**. The department's shop does not move, so the customer's
pincode is enough to say what the trip costs. On the **Delivery areas** page,
each pincode has:

- A **minimum order** for free delivery.
- A **charge** that applies below that minimum.

Both default to zero, which means free delivery with no minimum.

## For a farmer's produce

Priced **by distance**, because farmers are in different places. A farmer 2 km
away and a farmer 30 km away are two different journeys.

The **Distance charges** page holds the department's table, for example:

| Distance | Minimum order | Charge below it |
|---|---|---|
| 0 to 5 km | ₹100 | ₹20 |
| 5 to 15 km | ₹200 | ₹40 |
| 15 km and above | ₹250 | ₹50 |

A band runs from its lower figure up to **but not including** its upper one, so
0-5 and 5-15 fit together exactly with no gap and no overlap. Leave the last
band's upper figure empty so it covers every longer distance.

The page warns you if your bands leave a gap, overlap, or do not cover
everything. Take those warnings seriously: a gap means an order that falls into
it is charged nothing at all, and nobody notices until a farmer queries a payout.

## Charged per seller, then added up

If a customer buys from two farmers at once, **each farmer's part is charged
separately** and the two are added together. Each farmer's minimum spend is
judged against their own part, not the whole order.

So a ₹160 order from the near farmer can be free while a ₹30 side order from a
farmer five times farther still carries its charge. That is intended: reaching
free delivery with one farmer should not carry another farmer's trip for free.

The customer sees the breakdown on their order, per seller, with the distance.

## Turning distance charging on

It is **off until you set three things up**, in this order. Until then every
order is charged exactly as it was before, which is the safe default.

1. **Delivery areas**: add the latitude and longitude for each pincode. Open
   Google Maps, right click the place, and click the numbers at the top of the
   menu to copy them.
2. **Farmers**: set each farmer's pickup pincode. It must be a pincode that is
   on the Delivery areas list and has its location recorded.
3. **Distance charges**: add the bands.

If any piece is missing for a given farmer, their produce quietly falls back to
the customer's pincode terms. Nothing breaks; it just is not distance-priced yet.

## A note on the distances

The distance used is a straight line, not the road distance. Roads are longer,
typically by about a fifth in this terrain. That is a known and consistent bias,
and you should set the band prices knowing it. It also errs in the customer's
favour, which is the right way round to be wrong.

---

# Part 7: Setting up and looking after it

Technical. For whoever maintains Eco-Shop, not for daily office use.

## What runs where

| Piece | Where | Notes |
|---|---|---|
| Code | GitHub, `SNF1/ecoshop` | |
| Server and dashboard | Render | Free tier sleeps after 15 minutes idle |
| Database | Neon | Free tier, does not expire |
| Domain | `ecoshopkerala.com` | `www` is the canonical host |

**The database is on Neon, not Render, on purpose.** Render's free database is
deleted 30 days after it is created, which took the site down once during setup.
Never move it back.

**`www` is the canonical host.** `ecoshopkerala.com` redirects to
`www.ecoshopkerala.com`. Anything that talks to the API must point at the `www`
address, because a redirect across hosts drops the login token and requests
arrive unauthenticated.

## The free tier sleeps

After about 15 minutes with no traffic the server stops, and the next request
takes 30 to 50 seconds to wake it. Fine for a pilot. For a public service, a
first-time user who waits 50 seconds on a blank screen concludes it is broken.
Move to the cheapest paid Render tier before promoting it widely.

## Backups: read this one

The database holds **everything**: logins, farmers, the catalogue, every order,
the money ledger and the produce photos. Free database plans do not include
backups you can rely on, so backups are your job.

- **Take a copy at least monthly**, and always before any big change. Open the
  `scripts` folder and double-click `Backup Database.cmd`. Paste in the same
  connection string as `DATABASE_URL` in Render when it asks. Nothing appears
  on screen as you paste; that is normal.
- **Keep a copy off the machine.** A backup only on the computer that dies is
  not a backup.
- **Rehearse a restore.** A backup nobody has ever restored is a rumour, not a
  plan. This has not been done yet and should be.

## Security

A full audit against a seven-point pre-release checklist is in
[docs/security-audit.md](docs/security-audit.md). Two items are still open and
neither can be fixed in code:

- **Nothing watches the logs.** Failed logins are recorded and accounts lock
  after five failures, but no alert would wake anyone if someone attacked the
  login endpoint tonight.
- **The restore has never been rehearsed** (above).

## The Django admin

`https://www.ecoshopkerala.com/admin/` is the framework's raw database editor.
It is **not** the dashboard, and office staff should never need it. It bypasses
every business rule: deleting a row there really deletes it, skipping the soft
delete and voiding logic. Treat it as a developer's back door. Only controllers
can reach it.

## The Android app

There is a native Android app, signed and built, but **Eco-Shop is delivered as
an installable website (a PWA)**, which works on both Android and iPhone and
needs no app store. The app files are kept for the future.

If the Play Store route is ever revived, the relevant notes and the target API
level requirement are in
[docs/custom-domain-and-play-launch.md](docs/custom-domain-and-play-launch.md).

## Deploying a change

Push to `master`. Render rebuilds and runs migrations automatically. Setup,
environment variables and first-run steps are in [HANDOVER.md](HANDOVER.md).

## Online payments

Razorpay is planned but not enabled. Prepaid checkout is refused by the server
until it is, and the option is hidden in the app.

---

# Getting help

Contact GymBuddy India (Sanin Nisar Fahad).

When reporting a problem, say what you were doing, what you expected, and what
happened instead. If it involves an order, include the order number.
