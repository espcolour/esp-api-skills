---
name: esp-print-jobs
description: Price and send print jobs to PrintMX through MXAPI (mxapi.ai) and follow them to despatch. Use when building, testing or debugging an integration that prices or submits print orders through MXAPI, asks what a print job would cost, writes order JSON for flyers, leaflets, booklets, books, business cards or other print products, uploads artwork, checks job status or tracking, or handles MXAPI webhooks.
---

# MXAPI: pricing and sending print jobs

PrintMX prints and despatches your orders through MXAPI. You send an order as JSON; MXAPI prices it, PrintMX
validates it, creates it in production, fetches and processes the artwork, prints it and ships it. You follow it
by polling or webhooks. You can also just ask for a price first: a **price request** is priced and kept in MXAPI,
and never goes to production.

- **Base URL:** `https://mxapi.ai`. Every endpoint below is shown in full.
- **Live reference:** `https://mxapi.ai/docs` (OpenAPI at `https://mxapi.ai/openapi.json`). If anything here
  disagrees with the live OpenAPI document, the OpenAPI document wins.
- **Portal:** `https://mxapi.ai/portal`, where you create API keys, add colleagues, set up webhooks and see your
  jobs.
- **Helper script:** `scripts/esp_api.py` in this skill (Python 3.8+, standard library only).

## Endpoints

| Method and URL | Purpose |
|---|---|
| `POST https://mxapi.ai/api/external/auth/token` | Get an access token (form: `grant_type=client_credentials`, `client_id`, `client_secret`). |
| `GET https://mxapi.ai/api/external/whoami` | Check the token: which key and account it belongs to. |
| `GET https://mxapi.ai/api/external/v1/catalog` | Your products, SKUs, papers, component types and shipping aliases. |
| `GET https://mxapi.ai/api/external/v1/products` | Products that can be priced automatically, with product and binding ids. |
| `GET https://mxapi.ai/api/external/v1/products/{productId}` | One product: sizes, bindings, laminations, page limits, folds. |
| `GET https://mxapi.ai/api/external/v1/products/{productId}/papers?bindingId=…` | Its paper ids for a binding. |
| `POST https://mxapi.ai/api/external/v1/files` | Upload a small artwork PDF (multipart field `file`). |
| `POST https://mxapi.ai/api/external/v1/files/upload-grant` | Get a one-time upload link for a large PDF. |
| `GET https://mxapi.ai/api/external/v1/files/{fileId}` | An uploaded file's state. |
| `POST https://mxapi.ai/api/external/v1/jobs` with `"type": "PriceRequest"` | Price an order. Kept 30 days; never sent to production. |
| `GET https://mxapi.ai/api/external/v1/price-requests/{priceRequestId}` | Read a price request again (yours, last 30 days). |
| `POST https://mxapi.ai/api/external/v1/jobs` with `"type": "Order"` | Send an order to production (sandbox keys: held, never printed). |
| `POST https://mxapi.ai/api/external/v1/jobs?validateOnly=true` | Check an Order; creates nothing. |
| `GET https://mxapi.ai/api/external/v1/jobs?phase=&limit=&cursor=&channel=` | List your jobs, newest first. |
| `GET https://mxapi.ai/api/external/v1/jobs/{orderReference}` | A job in full: phase, production, tracking, files, timeline. |
| `PUT https://mxapi.ai/api/external/v1/jobs/{orderReference}` | Replace an Order with a changed version, until production starts. |
| `POST https://mxapi.ai/api/external/v1/jobs/{orderReference}/cancel` | Cancel an Order, until production starts. Irreversible. |
| `GET https://mxapi.ai/api/external/v1/jobs/{orderReference}/files/{printJobId}` | Download one component's artwork PDF. |
| `GET https://mxapi.ai/api/external/v1/webhooks` | List your webhooks. |
| `POST https://mxapi.ai/api/external/v1/webhooks` | Add a webhook (`{ "url": "https://…" }`); returns its secret once. |
| `PATCH https://mxapi.ai/api/external/v1/webhooks/{id}` | Change a webhook's URL or enabled flag. |
| `DELETE https://mxapi.ai/api/external/v1/webhooks/{id}` | Delete a webhook. |
| `POST https://mxapi.ai/api/external/v1/webhooks/{id}/rotate-secret` | Issue a new signing secret. |
| `POST https://mxapi.ai/api/external/v1/webhooks/{id}/test` | Send a signed `ping` now. |
| `GET https://mxapi.ai/api/external/v1/webhooks/{id}/deliveries` | Recent delivery attempts. |

`POST https://mxapi.ai/api/external/v1/quotes` is the older name for a price request. It still works, but use
`"type": "PriceRequest"` on `/jobs` instead.

## Rules for the assistant

1. **Secrets:**
   - Never ask the user to paste a client secret or token into the chat.
   - Never print, log, commit or echo secrets or tokens.
   - Let the helper script find credentials: the key saved by `login`, or `MXAPI_CLIENT_ID` / `MXAPI_CLIENT_SECRET`.
2. **Sign-in:** if `whoami` says "Not signed in", run `python scripts/esp_api.py login` and ask the user to click
   **Authorise** in the browser. Don't ask them to set environment variables unless they want to.
3. **"What would it cost?"** Send a **PriceRequest** (`price order.json`). Show the user each job's price, the
   total and the `priceRequestId`, and say prices include UK delivery and exclude VAT. There is one
   price per job: don't offer other service levels.
   A price request is never printed or charged, so it is safe with any key.
4. **Ordering:**
   - Every body you send to `POST https://mxapi.ai/api/external/v1/jobs` has `"type"`: `"PriceRequest"` or
     `"Order"`. The helper script sets it.
   - To order something already priced, send an Order with `"priceRequestId"` from that price request.
   - To order without a prior price, just send the Order: MXAPI prices it on arrival. Report the generated
     `priceRequest.priceRequestId` and the price charged.
   - **Never set `jobPricing.productionPrice`.** MXAPI sets it, and any value you send is replaced.
5. **Sandbox first:**
   - Default to a sandbox key (`esp_test_…`) and `validate` (`?validateOnly=true`) while building. A sandbox
     Order is created and held: it is never printed.
   - Submit with a live key (`esp_live_…`) only when the user explicitly asks: live orders are printed, shipped
     and charged.
6. **Names come from the catalog:** take product, paper and shipping names from the catalog. Never invent them;
   ask the user if nothing in the catalog fits.
7. **References:** give each new order a fresh, unique `orderReference`, such as a `TEST-` prefix for tests.
   - Resubmitting the same reference with the same content is a safe replay.
   - Different content under the same reference is refused.
8. **Unclear specifications:** ask the user rather than guess (size, paper, colours, pages, finish). A plausible
   order that's wrong still gets printed.
9. **Updates:** if the helper script says a newer version of this skill is available, tell the user once, with
   the update steps it printed, and carry on. PrintMX changes the API's rules from time to time, and an old copy
   can give wrong advice.

## Authentication and setup

A skill is only instructions; the calls are made by whatever runs code for the assistant (a terminal, a coding
agent, or your own integration). Credentials stay in that environment, never in the conversation.

1. **Sign in with the browser (easiest).** Run `python scripts/esp_api.py login`.
   - It opens the MXAPI portal in the browser and prints a code such as `BCDF-GHJK`. The user checks the code
     matches, picks sandbox or live, and clicks **Authorise**.
   - A new API key for this computer (labelled `CLI: <computer name>`) is saved in `~/.mxapi/credentials.json`
     (`MXAPI_CONFIG_DIR` moves it). Every later command uses it, with no restart and nothing to paste.
   - If `login` prints "Not authorised yet", the user hasn't clicked Authorise yet: tell them to, then run
     `login` again. It carries on with the same code for 10 minutes.
   - As the assistant: run `login` yourself, tell the user to authorise it in the browser, and never ask for the
     secret. `python scripts/esp_api.py logout` forgets the saved key; revoke it in the portal to disable it.
2. **Or use environment variables** (CI, servers, or to override the saved login). Create a key in the portal
   under **API keys**: you get a client id (`esp_test_…` for sandbox, `esp_live_…` once PrintMX has made your
   account live) and a secret that is shown once. Set them where the code runs, never in the chat. In PowerShell:

   ```powershell
   $env:MXAPI_CLIENT_ID = "esp_test_..."
   $env:MXAPI_CLIENT_SECRET = Read-Host "MXAPI secret"
   ```

   Or in bash:

   ```bash
   export MXAPI_CLIENT_ID=esp_test_...
   read -rs MXAPI_CLIENT_SECRET && export MXAPI_CLIENT_SECRET
   ```

   Environment variables win over the saved login. A coding agent only sees variables set before it started.
   Optional: `MXAPI_BASE_URL` (default `https://mxapi.ai`), `MXAPI_SKIP_UPDATE_CHECK=1`.
3. **Check it works:** `python scripts/esp_api.py whoami` (it says where the credentials came from).
4. **Tokens.** The API uses OAuth2 client credentials.
   - `POST https://mxapi.ai/api/external/auth/token` with `Content-Type: application/x-www-form-urlencoded` and the
     form fields `grant_type=client_credentials`, `client_id` and `client_secret`. It returns
     `{ "access_token", "token_type": "Bearer", "expires_in": 900 }`.
   - Send the token as `Authorization: Bearer <access_token>`. It lasts 15 minutes; get a new one when it expires.
   - The helper script fetches a token on every call, from the saved login or the environment variables.
   - Your PrintMX customer account is taken from the key; no call takes a customer parameter. Never ask the user for a customer code.
5. **Revoking a key.** Revoke a key in the portal when it is no longer needed or may have leaked. It stops working
   at once; any tokens already issued expire within 15 minutes.

**Where it works:**
- Coding agents and terminals that run on your machine or CI (for example Claude Code, Cursor or Codex) read the
  environment variables directly.
- Chat apps whose code runs in a hosted sandbox may not be able to reach `mxapi.ai` or hold secrets safely. Use
  them to write and check order JSON, and send it from your own machine or system.

## 1. Read the catalog first

`GET https://mxapi.ai/api/external/v1/catalog` (`python scripts/esp_api.py get /api/external/v1/catalog`) returns:

- `products`: valid `productName` values, which are PrintMX product groups. Matching ignores case and spaces.
- `yourProducts`: SKUs PrintMX has set up for you (`skuCode`), and the product each becomes. A SKU only chooses
  the product; still send the specifications.
- `components`: `Text`, `Cover`. A single-part item is one `Text`; only books and booklets add a `Cover`.
- `papers`: paper names, with type, gsm and thickness in microns (`microns`, when known), for `productSpecs.paper`.
- `shipping`: your shipping aliases, for `deliveryCanonicalUri`.

### Products and papers by id (the surest way to an exact price)

1. `GET /products` gives each `productId` and its `bindingId`s.
2. `GET /products/{productId}/papers?bindingId=…` gives each `paperId`, its `name`, `use` (`inside` or `cover`) and `orderable`.
3. Send them in the PriceRequest **and** in the Order, on top of `productName`:

```json
{ "productName": "Small Format", "productId": "<productId>", "quantity": 500,
  "components": [{ "type": "Text", "artworkUrl": "…",
    "productSpecs": { "size": "148 x 210 mm", "color": "4/4", "paperId": "<paperId>" },
    "processing": { "bindingId": "none" } }] }
```

- The ids are optional, and names still work. With an id, `paper` and `bindingType` can be left out; if both are sent they must agree.
- `paperId` and `bindingId` need `productId`. For a book, put `bindingId` on the Text component.
- Folded work also needs `processing.foldingType`.
- A paper with `orderable: false` can be priced but not ordered by id. Choose another, or ask PrintMX.
- Don't store the lists for long, and never invent an id: read them again (they can change).
- A wrong id in a PriceRequest is that job's `code` (`unknown_product_id`, `unknown_binding_id`, `unknown_paper_id`, `paper_mismatch`,
  `binding_mismatch`, `product_id_required`, `fold_required`). In an Order it is `422 invalid_ids`, with each problem in `details`.

## 2. Artwork

Not needed for a price request. For an Order, each component needs one print-ready PDF in `artworkUrl`, in
either of these forms, up to 2 GB:

- **A public https URL** that PrintMX can fetch with a plain GET. No credentials in the URL, no redirects, and the
  host must be public.
- **An uploaded file:** `esp-file://{fileId}`. Upload the file first:
  - **Helper script:** `python scripts/esp_api.py upload artwork.pdf` prints the `artworkUrl` to use.
  - **Small files:** `POST https://mxapi.ai/api/external/v1/files` (multipart, field `file`) returns
    `{ "fileId": ... }`.
  - **Large files:**
    1. `POST https://mxapi.ai/api/external/v1/files/upload-grant` with `{ "fileName": "a.pdf", "sizeBytes": 123 }`.
       It returns `fileId` and `uploadUrl`.
    2. Send the raw bytes with no auth header: `curl -T a.pdf "<uploadUrl>"`.

A flyer, poster or business card has one PDF, on its `Text` component. A book has two PDFs: the inside pages on
the `Text` component, and the cover spread on the `Cover` component. A self-cover booklet has one PDF, every page on `Text`.

### Your own packing slip

Send your packing slip as a PDF in `order.clientSuppliedPackingSlip`, as a public https URL or an upload
(`esp-file://{fileId}`), like artwork. It is printed in black on a 100 × 150 mm label with the courier label.

- One page, up to 10 MB. Make it 100 × 150 mm: a larger page is scaled down to fit, so small text may not be readable.
- One slip is printed for each delivery, not each box.
- Every delivery on the order gets the same slip. To send a different slip to each address, send a separate Order for each.
- An upload that isn't one readable page is refused with `400 invalid_order`. A URL is fetched after the order is
  accepted, so a problem with it shows on the job as `needs_attention`, and no order is made.

## 3. Price requests and orders

Both go to `POST https://mxapi.ai/api/external/v1/jobs` with `Content-Type: application/json`, and the body says
which it is:

```json
{ "type": "PriceRequest", "order": { … } }
{ "type": "Order",        "order": { … } }
```

A body without `type` is treated as an Order (for older integrations); always send it. Any other `type` is
`400 invalid_type`.

### Price request: "what would it cost?"

`python scripts/esp_api.py price order.json` sends the file as a PriceRequest (`quote` does the same). Use the
same order JSON as an Order; artwork isn't needed. Include the delivery postcode if you know it: without one, the
job is priced to UK mainland.

- **Never goes to production**, with a sandbox key or a live key. Nothing is printed or charged.
- Answer `200`: `type: "PriceRequest"`, `priceRequestId` (e.g. `PR-1A2B3C4D`; `quoteId` is the same value and is
  deprecated), `serviceLevel`, `totalExVat`, `quotedAt`, `validUntil`, `notes`, and `jobs[]`:
  - `status: "priced"` with `priceExVat`, the one price for the job, plus `workingDays` and `dispatchDate`;
  - or `status: "price_on_request"` with `code` and `message`, and sometimes `field` (what to change), `fix` (what to
    send instead), `reasons` or `offeredPages`: it can't be priced automatically. Tell the user the reason. Change the
    job only with their agreement, then send a new PriceRequest.
  - `awaitingPrice: true` on such a job means a PrintMX estimator is pricing it by hand. Tell the user, keep the
    `priceRequestId`, and read the price request again later (below) rather than polling: the account owner is emailed
    when it is done. The job then has `status: "priced"`, `pricedBy: "estimator"` and perhaps a `note` and a `breakdown`, or `code: "declined"` with the
    reason. Sending the same PriceRequest again answers with the same `priceRequestId`.
  - A priced job may have `assumed`: choices the order didn't make, such as `["White Endpapers"]`. Tell the user.
  - `totalExVat` is the sum, or `null` if any job is `price_on_request`.
- Each price is the **full price for the job**, including delivery to every UK address on it, excluding VAT
  (`deliveryIncluded: true`). The minimum is £25 per job. Jobs going outside the UK are `price_on_request`.
- **Speed:** `order.serviceLevel` is `Standard` (when left out), `Saver` or `Express`, and the prices are for that one. To
  compare speeds, send one PriceRequest for each. Order with the same `serviceLevel` as was priced. An account
  without a price for a speed gets `price_on_request` with `service_level_not_priced`.
- **Several addresses:** price them as one job with every address in `deliveries` (up to 50), never as a job each: that
  charges for making it again each time. Each delivery needs a `quantity`, and they must add up to the job's.
- Send the postcodes for an exact price. London's congestion zone, the Isle of Wight, Northern Ireland, the Scottish Highlands and the
  offshore islands cost more. Without a postcode it is priced to UK mainland.
- `workingDays` and `dispatchDate` count from the day of the price request; `dispatchDate` moves on if you order later.
- Kept in MXAPI for **30 days** (an estimator's answer starts a new 30 days). Read it again with `GET https://mxapi.ai/api/external/v1/price-requests/{priceRequestId}`
  (`python scripts/esp_api.py price-request PR-1A2B3C4D`); `expired` says whether it has run out.
- Up to 20 jobs per request and 300 price requests per key per hour (`429`). `503`: pricing is unavailable for
  now; retry shortly.

Show the user the prices and the `priceRequestId`, and order only on their go-ahead.

### Order at the price of a price request

Send the Order with the id in the order:

```json
{ "type": "Order", "order": { "orderReference": "TEST-1001", "priceRequestId": "PR-1A2B3C4D", "jobs": [ … ] } }
```

- Each job is charged the price from that request. Nothing is added for delivery.
- Keep the jobs as priced: quantity, size, paper, colours, finish, binding, pages and fold. The delivery address
  can be added or changed as long as delivering there costs no more than was priced. Otherwise the Order is
  refused with `422 price_request_mismatch` (`details` name the job) and nothing is created: send a new
  PriceRequest.
- `422 price_request_not_found`: unknown id, or another account's. `422 price_request_expired`: older than 30 days.
- `422 price_request_not_priced`: an estimator hasn't priced the job yet. Wait for the price, or send the Order without the
  id (below).
- The user can accept or reject an estimator's price on the portal's Prices page, and download its quote document there. Ordering
  with the `priceRequestId` accepts it, so get the user's yes first. `422 price_request_rejected`: it was rejected; send a new PriceRequest.
- An estimator's price is for the job exactly as sent: the service level and the delivery addresses must match too.
- A job that is `price_on_request` can't be ordered by `priceRequestId`; send the Order without it (below).

### Order without a price request

Just send the Order. MXAPI prices it on arrival, charges those prices and stores them as a new price request. The
answer has:

```json
"priceRequest": { "priceRequestId": "PR-9F8E7D6C", "generated": true }
```

plus the response header `MXAPI-Price-Request-Id`. Report that id to the user, and the price charged
(`GET https://mxapi.ai/api/external/v1/price-requests/{priceRequestId}` shows it). If `unpricedJobs` is present,
those jobs (by index) couldn't be priced automatically.

**`onHoldForPrice: true`** means a job has no price at all, so the order is **on hold** (`phase: "on_hold"`) and is not
produced yet. An estimator prices it and the account owner is emailed. Tell the user: production starts only when the
price is accepted, so a late answer can miss the required date. To accept it, either:

- use the portal's Prices page (it can also be rejected there, with a reason), or
- once `GET /price-requests/{priceRequestId}` shows the price, and with the user's yes, `PUT` the same order to
  `/jobs/{orderReference}` with `"priceRequestId"` set to that id, within 30 days of the price.

The order can still be changed or cancelled while it is on hold.

An Order that names a `priceRequestId` gets `"priceRequest": { "priceRequestId": "PR-…", "generated": false }`.

### Sandbox and live

| | Price request | Order |
|---|---|---|
| Sandbox key (`esp_test_…`) | Priced, kept 30 days, never in production | Created and **held**: never printed (`on_hold`, `intake.sandbox: true`) |
| Live key (`esp_live_…`) | Priced, kept 30 days, never in production | **Printed, shipped and charged** |

`?validateOnly=true` (`validate order.json`) checks an Order and creates nothing, with either key.

### Helper commands

- `price order.json`: PriceRequest. `price-request PR-…`: read one again.
- `validate order.json`: Order with `?validateOnly=true`.
- `submit order.json`: Order. `update REF order.json`: `PUT https://mxapi.ai/api/external/v1/jobs/{REF}`.

`order.json` is `{ "order": { … } }`; the script adds `"type"` (`price` always sends `PriceRequest`; the others
send `Order` unless the file says otherwise).

### The order JSON

An order has one or more **jobs**. A job is one product line. It has one or more **components** (`Text` and,
for books and booklets, `Cover`), each with its own artwork and specifications, and one or more **deliveries**.

#### Order fields

| Field | Required | Notes |
|---|---|---|
| `orderReference` | yes (Order) | 1–80 characters: letters, digits, `.`, `_` or `-`, starting with a letter or digit. Your key for this order; stored in upper case. |
| `customerCode` | no | Leave it out. MXAPI takes your customer from your API key and ignores any value sent. |
| `currency` | yes | `GBP`. |
| `priceRequestId` | no | A `PR-…` id from a price request in the last 30 days. See above. |
| `requiredDate` | no | `YYYY-MM-DD`: the despatch date you need. |
| `serviceLevel` | no | `Standard` (when left out), `Saver` or `Express`: how fast it is made, and the price. Send the one that was priced. |
| `description` | no | Up to 500 characters; a note for PrintMX. |
| `poNumber` | no | Up to 35 characters. Kept on the order and shown on invoices as its reference. |
| `clientSuppliedPackingSlip` | no | Your own packing slip, printed and sent with each delivery. See [Your own packing slip](#your-own-packing-slip). |
| `jobs` | yes | 1–200 jobs (up to 20 in a price request). |

#### Job fields

| Field | Required | Notes |
|---|---|---|
| `description` | yes | Up to 200 characters, unique within the order, e.g. `"Spring flyer A5"`. |
| `productName` or `skuCode` | yes | `productName` from `catalog.products`, or one of your SKUs from `catalog.yourProducts`. |
| `quantity` | yes | Number of copies, at least 1. |
| `title`, `author` | no | For books. |
| `productionDays` | no | Working days. PrintMX works it out if you leave it out. |
| `jobPricing` | no | Leave it out: MXAPI sets the price, which already includes delivery. |
| `components` | yes | `Text`, plus `Cover` for a book or booklet; each type at most once. See below. |
| `deliveries` | yes (Order) | At least one. See below. |

#### Component fields

| Field | Notes |
|---|---|
| `type` | `"Text"` or `"Cover"`. A single-part item (flyer, leaflet, poster, business card) is one `Text`, never a `Cover`: a lone `Cover` is turned into `Text`. A book or booklet is `Text` (inside pages) plus `Cover`; a self-cover booklet is one `Text` with every page. |
| `artworkUrl` | Required on an Order. See [Artwork](#2-artwork). |
| `productSpecs.size` | **Finished trimmed size, as `"width x height mm"`**, e.g. `"148 x 210 mm"` for A5 portrait. Names such as `"A5"` are not understood by production: they are treated as A4. |
| `productSpecs.paper` | A name from `catalog.papers`. Include the weight, e.g. `350gsm`. Names PrintMX doesn't recognise come back as warnings. |
| `productSpecs.color` | Inks per side, `"front/back"`: `"4/4"` (colour both sides), `"4/0"` (colour one side), `"4/1"`, `"1/1"`, `"1/0"`. Defaults to `"4/4"`. |
| `productSpecs.lamination` | Finish, e.g. `"Matt"`, `"Gloss"`, `"Soft Touch"`, `"Anti-scuff"`, or `"None"`. On a book, usually the Cover only; on a flat item, on its Text. Hardbacks must have it. |
| `productSpecs.pages` | Page count. For books, the `Text` component has the inside page count (for a self-cover booklet, the whole booklet). The `Cover` follows its colour: `2` pages when only the outside is printed (`4/0`), `4` when the inside is printed too (`4/4`). PrintMX sets the cover count from the colour, so never copy the inside page count onto it. Not needed for flat items. |
| `productSpecs.orientation` | `"Portrait"` or `"Landscape"`. |
| `productSpecs.spineWidthMm` | Spine width in mm, if you know it. Otherwise PrintMX works it out from the inside pages and the inside paper's thickness (`catalog.papers[].microns`): (pages ÷ 2) × thickness, plus 0.5 mm for perfect bound / PUR or 5.5 mm for case bound. |
| `processing.bindingType` | E.g. `"Saddle Stitched"`, `"Perfect Bound"`, `"Wiro"`, `"Case Bound"`. Always send it for booklets and books, and make sure it agrees with the product. |
| `processing.foldingType` | For folded leaflets: `"Half Fold"`, `"Roll Fold"`, `"Z Fold"`, `"Gate Fold"`, `"Double Parallel Fold"` or `"Cross Fold"`. Pricing needs one of these. |
| `processing.creasing` | `true` / `false`. |
| `processing.edge` | Corners or edge treatment, e.g. `"Round Corners"`. |
| `processing.preDrilledHoles`, `processing.eyelets` | E.g. `"2 holes"`. |
| `processing.spineColour`, `processing.endPaperColour`, `processing.headTailBand`, `processing.ribbon` | For case-bound books, by colour, e.g. `"White"`, `"Bright Red"`, or `"None"`. A price without `endPaperColour` uses white. |
| `processing.packagingType`, `processing.envelopes` | E.g. shrink-wrapping in bundles, matching envelopes. |
| `processing.fsc` | `true` for FSC-certified paper. |

How these fields are used:

- **Read automatically:** `size`, the paper's type and gsm, `color` and `pages` (and the fold and finish, for
  pricing).
- **Read by PrintMX staff:** everything else is stored on the job as written. Be explicit and use plain English.
- If a product needs something the fields don't cover, put it in the order or job `description` and tell PrintMX.

#### Delivery fields

| Field | Required | Notes |
|---|---|---|
| `contactName` or `company` | one of them | An order with neither is refused. |
| `addressLine1`, `city` | yes | `addressLine2`, `county` and `postcode` are optional, but give the postcode for UK addresses. |
| `country` | yes | ISO 3166-1 alpha-2, e.g. `GB`. |
| `email`, `phone` | no | Recommended: the carrier uses them. |
| `deliveryInstructions` | no | Up to 75 characters, e.g. `"Deliver to the loading bay, ring 10 minutes before"`. Printed on the delivery note, and passed to the driver when the carrier is DX. Other carriers don't receive it, so put anything they need in the address too. |
| `quantity` | with 2+ deliveries | Copies to this address. All delivery quantities must add up to the job quantity. |
| `deliveryCanonicalUri` | no | One of your `catalog.shipping` aliases. Leave it out for PrintMX's default service. |

## 4. Examples by product

Business cards and flyers, single- or double-sided, are **`Small Format`**. The other product names below are
examples; always use the exact names from your `catalog.products`. Put your real artwork URLs, paper names and
addresses in place of the placeholders. Each example is one entry of `order.jobs`.

Every example uses the same address, written as `DELIVERY` below:

```json
{ "contactName": "Jane Smith", "company": "Example Ltd", "addressLine1": "1 High Street", "city": "Leeds",
  "postcode": "LS1 1AA", "country": "GB", "email": "jane@example.com", "phone": "0113 000 0000" }
```

### Flyer (A5, single- or double-sided)

```json
{
  "description": "Spring flyer A5",
  "productName": "Small Format",
  "quantity": 500,
  "components": [
    { "type": "Text", "artworkUrl": "https://example.com/flyer.pdf",
      "productSpecs": { "size": "148 x 210 mm", "paper": "<catalog paper, e.g. 170gsm silk>", "color": "4/4", "orientation": "Portrait" } }
  ],
  "deliveries": [ DELIVERY ]
}
```

For a single-sided flyer, use `"color": "4/0"`.

### Business cards (85 × 55 mm)

```json
{
  "description": "Business cards - J Smith",
  "productName": "Small Format",
  "quantity": 250,
  "components": [
    { "type": "Text", "artworkUrl": "esp-file://<fileId>",
      "productSpecs": { "size": "85 x 55 mm", "paper": "<catalog paper, e.g. 400gsm silk>", "color": "4/4", "lamination": "Matt", "orientation": "Landscape" } }
  ],
  "deliveries": [ DELIVERY ]
}
```

### Folded leaflet (A4 folded to DL)

```json
{
  "description": "Menu leaflet",
  "productName": "Folded",
  "quantity": 1000,
  "components": [
    { "type": "Text", "artworkUrl": "https://example.com/menu.pdf",
      "productSpecs": { "size": "210 x 297 mm", "paper": "<catalog paper>", "color": "4/4" },
      "processing": { "foldingType": "Roll Fold", "creasing": true } }
  ],
  "deliveries": [ DELIVERY ]
}
```

`size` is the flat (unfolded) size; the fold goes in `foldingType`.

### Stitched booklet (A5, 16 pages plus cover)

```json
{
  "description": "Event programme",
  "productName": "Stitched",
  "quantity": 200,
  "components": [
    { "type": "Cover", "artworkUrl": "https://example.com/programme-cover.pdf",
      "productSpecs": { "size": "148 x 210 mm", "paper": "<catalog paper, e.g. 250gsm silk>", "color": "4/4", "pages": 4 },
      "processing": { "bindingType": "Saddle Stitched" } },
    { "type": "Text", "artworkUrl": "https://example.com/programme-inside.pdf",
      "productSpecs": { "size": "148 x 210 mm", "paper": "<catalog paper, e.g. 130gsm silk>", "color": "4/4", "pages": 16 } }
  ],
  "deliveries": [ DELIVERY ]
}
```

For a **self-cover** booklet, where the cover is the same paper as the inside and is printed with it, send one `Text`
component and no `Cover`: one PDF with every page in order, and `pages` is the whole booklet, cover pages included
(a 16-page self-cover booklet is `"pages": 16`). Put `"processing": { "bindingType": "Saddle Stitched" }` on the `Text`.
A laminated or heavier cover is not a self cover: send it as its own `Cover`.

### Perfect-bound book (paperback)

```json
{
  "description": "Novel - first print",
  "productName": "Perfect Bound",
  "quantity": 100,
  "title": "The Example",
  "author": "A. Writer",
  "components": [
    { "type": "Cover", "artworkUrl": "https://example.com/book-cover.pdf",
      "productSpecs": { "size": "129 x 198 mm", "paper": "<catalog paper, e.g. 300gsm silk>", "color": "4/0", "lamination": "Matt", "pages": 2 },
      "processing": { "bindingType": "Perfect Bound" } },
    { "type": "Text", "artworkUrl": "https://example.com/book-inside.pdf",
      "productSpecs": { "size": "129 x 198 mm", "paper": "<catalog paper, e.g. 80gsm uncoated>", "color": "1/1", "pages": 240 } }
  ],
  "deliveries": [ DELIVERY ]
}
```

### One job, several addresses

With more than one delivery, give each a `quantity`, and the quantities must add up to the job quantity:

```json
"quantity": 300,
"deliveries": [
  { "contactName": "Leeds office", "addressLine1": "1 High Street", "city": "Leeds", "postcode": "LS1 1AA", "country": "GB", "quantity": 200 },
  { "contactName": "York office", "addressLine1": "2 Low Street", "city": "York", "postcode": "YO1 1AA", "country": "GB", "quantity": 100 }
]
```

### A complete price request, then the order

```json
{
  "type": "PriceRequest",
  "order": {
    "currency": "GBP",
    "jobs": [ { "...": "one or more jobs as above; artwork and deliveries optional" } ]
  }
}
```

```json
{
  "type": "Order",
  "order": {
    "orderReference": "TEST-1001",
    "priceRequestId": "PR-1A2B3C4D",
    "currency": "GBP",
    "requiredDate": "2026-12-20",
    "jobs": [ { "...": "the same jobs as priced, with artwork and deliveries" } ]
  }
}
```

Leave out `priceRequestId` to have the Order priced when it arrives. Never add `jobPricing.productionPrice`.

## 5. Responses

| Status | Meaning |
|---|---|
| `200` with `type: "PriceRequest"` | The prices. Nothing was sent to production. |
| `202` | Order accepted: phase `received`, with a `receiptId`, and `priceRequest`. PrintMX creates the order in the background. |
| `202` with phase `queued` | PrintMX was briefly unreachable, so the order was queued. It is replayed automatically; don't resend it. |
| `200` with `replayed: true` | Same reference and same content as before. Nothing new was created. |
| `200` with phase `validated` | Returned for `validateOnly=true`: the order is valid. Nothing was written. |
| `400 invalid_type` | `type` isn't `"Order"` or `"PriceRequest"`, or a PriceRequest was sent with `PUT`. |
| `400 invalid_request` / `invalid_json` / `body_required` | The body's format is wrong. `details[]` lists every problem with its path, e.g. `order.jobs[0].quantity`. |
| `400 invalid_order` | A business rule failed (product, artwork, delivery…). Read `details[]`. |
| `409 order_reference_in_use` | The reference was used before for different content, or by another channel. Use a new reference. |
| `415 unsupported_media_type` | The request wasn't JSON. Send `Content-Type: application/json`. |
| `422 price_request_mismatch` / `price_request_not_found` / `price_request_expired` | The Order's `priceRequestId` can't be used. Nothing was created. |
| `429 rate_limited` | More than 300 price requests this hour. |
| `503` | Pricing unavailable (PriceRequest), or a `validateOnly` call while PrintMX is unreachable: retry shortly. |
| `401` / `403` | The token is missing or has expired, or the key lacks the scope needed. |

Errors always use the envelope `{ "code", "message", "details": [ { "field", "message" } ], "warnings"? }`.

**Warnings are not errors.** They flag:
- unknown fields, with a "Did you mean …?" suggestion;
- names PrintMX doesn't recognise, such as paper names.

Fix them before going live: an unknown field is ignored, and an unknown paper is matched by hand.

## 6. Follow the order

`GET https://mxapi.ai/api/external/v1/jobs/{orderReference}` returns:
- `phase` and PrintMX `status`, and your `poNumber`;
- intake details: if `intake.error` is set, read it, fix the order and resubmit;
- production progress for each component;
- `deliveries[]` with `carrier`, `trackingNumber` and `trackingUrl`;
- `files[]`, with artwork download links;
- `timeline`.

`GET https://mxapi.ai/api/external/v1/jobs?phase=&limit=&cursor=` lists your jobs, newest first.

**Phases to know:**
- `needs_attention`: PrintMX could not create the order, for example because the artwork could not be fetched or
  was not a PDF. The reference is free again, so fix the problem and resubmit.
- `on_hold` with `intake.sandbox: true`: a sandbox order. It is never produced.
- `on_hold` with "production starts once you accept the price": see `onHoldForPrice` above.

**Changing or cancelling:** possible until production starts. `GET` the job first: its `allowedActions` include
`"update"` and `"cancel"` while it can still be changed.
- **Update:** `PUT https://mxapi.ai/api/external/v1/jobs/{orderReference}` with `{ "type": "Order", "order": { … } }`:
  the whole order again, changed, with the same `orderReference`. It is priced like a new Order (with
  `priceRequestId`, or on arrival). `202 update_accepted`: PrintMX applies it in the background, then `GET` the
  job: if `intake.status` is `Failed`, the update was refused (`intake.error` says why) and the order is
  unchanged. `200 unchanged`: it was already the current version.
- **Cancel:** `POST https://mxapi.ai/api/external/v1/jobs/{orderReference}/cancel`. Irreversible: confirm with the
  user first.
- **Refusals:** `409 not_updatable` / `not_cancellable` once production has started (contact PrintMX support);
  `409 order_busy` while the previous version is still being processed (wait a minute); `409 wrong_environment`:
  sandbox keys change sandbox orders only, live keys live orders only.
- Never change a live order unless the user explicitly asks for that order to be changed.

## 7. Webhooks (optional)

Set up a webhook in the portal, or with `POST https://mxapi.ai/api/external/v1/webhooks` and
`{ "url": "https://…" }`. The `secret` is returned once; store it like the API secret. Manage them with the
webhook endpoints in the [Endpoints](#endpoints) table.

**Events:**
- `job.created`: the order exists in production.
- `job.status_changed`: the first time an order reaches each `status`. Checked every minute, so a status that lasts only seconds can be
  missed, and going back to an earlier status isn't sent again. A changed despatch date alone sends nothing.
- `job.tracking_added`: a parcel has a tracking number. Sent once for each, so a part despatch sends one for each parcel as it goes.
- `job.intake_failed`: the order could not be created; `message` says why.
- `ping`, sent by the test button or `POST https://mxapi.ai/api/external/v1/webhooks/{id}/test`

**Headers:** every request carries `X-ESP-Event`, `X-ESP-Event-Id` and `X-ESP-Signature: t={unix},v1={hex}`.

**Body:** the same for every event; a field with nothing to say is left out.

```json
{ "event": "job.tracking_added", "eventId": "wh:12:order:880120:tracking:…", "occurredUtc": "2027-01-06T10:15:00Z",
  "orderReference": "PO-1001", "productionOrderId": 880120, "phase": "despatched", "status": "…", "statusId": 1,
  "requiredDespatchDate": "2027-01-06T00:00:00",
  "parcels": [ { "deliveryId": 1, "carrier": "DX", "trackingNumber": "…", "trackingUrl": "https://…", "despatchedUtc": "…", "status": "…" } ] }
```

**Verifying a request:**
- Compute `hex(HMAC-SHA256(secret, "{t}.{raw body}"))` and compare it with `v1` in constant time.
- Reject an old `t`.
- De-duplicate on `X-ESP-Event-Id`: a retry resends the same id.
- Answer `2xx` quickly. A failed delivery is tried up to 8 times over about 4 hours, waiting longer each time, then dropped.
  Read open orders now and then as well, in case your endpoint was down for longer.

A new webhook's first run only records the current state; you get events for changes after that.

## Debugging checklist

- **`400 invalid_type`:** send `"type": "Order"` or `"type": "PriceRequest"` at the top level, next to `order`.
- **`422 price_request_mismatch`:** a job changed since it was priced. Send a new PriceRequest, or leave
  `priceRequestId` out so the Order is priced on arrival.
- **Token refused or `401`:**
  - check that `MXAPI_CLIENT_ID` and `MXAPI_CLIENT_SECRET` are set and belong to the same key;
  - check that the key isn't revoked;
  - a token lasts 15 minutes, so get a new one.
- **`400 invalid_order` on `productName`, or `unknown_product` on a price:** use a name exactly as it appears in
  `catalog.products`, or your SKU in `skuCode`.
- **`binding_required`:** the job has pages, or a cover, but doesn't say how it is bound. Send `processing.bindingType`,
  or `processing.foldingType` for folded work.
- **Size printed wrong:** use `"width x height mm"`, never `"A5"` or `"A4"`.
- **Artwork errors:**
  - a URL must be public https, reachable without a login, and return a PDF;
  - an uploaded file must have finished uploading and be a PDF.
- **`409` on resubmit:** you changed the order but kept the reference. Use a new reference.
- **Stuck in `received` for more than a few minutes:** check
  `GET https://mxapi.ai/api/external/v1/jobs/{orderReference}` for `intake.error`, then contact PrintMX with the
  `orderReference` and `receiptId`.
