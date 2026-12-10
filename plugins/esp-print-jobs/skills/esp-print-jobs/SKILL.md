---
name: esp-print-jobs
description: Send print jobs to ESPColour through the ESP partner API and follow them to despatch. Use when building, testing or debugging an integration that submits orders to ESP (partner-api.printesp.co.uk), writes order JSON for flyers, leaflets, booklets, books, business cards or other print products, uploads artwork, checks job status or tracking, or handles ESP webhooks.
---

# ESPColour partner API: print jobs

ESPColour prints and despatches your orders. You send an order as JSON; ESP validates it, creates it in
production, fetches and processes the artwork, prints it and ships it. You follow it by polling or webhooks.

- **Base URL:** `https://partner-api.printesp.co.uk`
- **Live reference:** `https://partner-api.printesp.co.uk/docs` (OpenAPI at `/openapi.json`). If anything here
  disagrees with the live OpenAPI document, the OpenAPI document wins.
- **Portal:** `https://partner-api.printesp.co.uk/portal`, where you create API keys, add colleagues, set up
  webhooks and see your jobs.
- **Helper script:** `scripts/esp_api.py` in this skill (Python 3.8+, standard library only).

## Rules for the assistant

1. **Secrets:**
   - Never ask the user to paste a client secret or token into the chat.
   - Never print, log, commit or echo secrets or tokens.
   - Let the helper script find credentials: the key saved by `login`, or `ESP_CLIENT_ID` / `ESP_CLIENT_SECRET`.
2. **Sign-in:** if `whoami` says "Not signed in", run `python scripts/esp_api.py login` and ask the user to click
   **Authorise** in the browser. Don't ask them to set environment variables unless they want to.
3. **Sandbox first:**
   - Default to a sandbox key (`esp_test_…`) and `validate` (`?validateOnly=true`) while building.
   - Submit with a live key (`esp_live_…`) only when the user explicitly asks: live orders are printed, shipped
     and charged.
4. **Names come from the catalog:** take product, paper and shipping names from the catalog. Never invent them;
   ask the user if nothing in the catalog fits.
5. **References:** give each new order a fresh, unique `orderReference`, such as a `TEST-` prefix for tests.
   - Resubmitting the same reference with the same content is a safe replay.
   - Different content under the same reference is refused.
6. **Unclear specifications:** ask the user rather than guess (size, paper, colours, pages, finish). A plausible
   order that's wrong still gets printed.
7. **Updates:** if the helper script says a newer version of this skill is available, tell the user once, with
   the update steps it printed, and carry on. ESP changes the API's rules from time to time, and an old copy can
   give wrong advice.

## Authentication and setup

A skill is only instructions; the calls are made by whatever runs code for the assistant (a terminal, a coding
agent, or your own integration). Credentials stay in that environment, never in the conversation.

1. **Sign in with the browser (easiest).** Run `python scripts/esp_api.py login`.
   - It opens ESP API Hub in the browser and prints a code such as `BCDF-GHJK`. The user checks the code
     matches, picks sandbox or live, and clicks **Authorise**.
   - A new API key for this computer (labelled `CLI: <computer name>`) is saved in `~/.esp/credentials.json`.
     Every later command uses it, with no restart and nothing to paste.
   - If `login` prints "Not authorised yet", the user hasn't clicked Authorise yet: tell them to, then run
     `login` again. It carries on with the same code for 10 minutes.
   - As the assistant: run `login` yourself, tell the user to authorise it in the browser, and never ask for the
     secret. `python scripts/esp_api.py logout` forgets the saved key; revoke it in ESP API Hub to disable it.
2. **Or use environment variables** (CI, servers, or to override the saved login). Create a key in ESP API Hub
   under **API keys**: you get a client id (`esp_test_…` for sandbox, `esp_live_…` once ESP has made your account
   live) and a secret that is shown once. Set them where the code runs, never in the chat. In PowerShell:

   ```powershell
   $env:ESP_CLIENT_ID = "esp_test_..."
   $env:ESP_CLIENT_SECRET = Read-Host "ESP secret"
   ```

   Or in bash:

   ```bash
   export ESP_CLIENT_ID=esp_test_...
   read -rs ESP_CLIENT_SECRET && export ESP_CLIENT_SECRET
   ```

   Environment variables win over the saved login. A coding agent only sees variables set before it started.
3. **Check it works:** `python scripts/esp_api.py whoami` (it says where the credentials came from).
4. **Tokens.** The API uses OAuth2 client credentials.
   - `POST /api/external/auth/token` with the form fields `grant_type=client_credentials`, `client_id` and
     `client_secret`. It returns `{ "access_token", "token_type": "Bearer", "expires_in": 900 }`.
   - Send the token as `Authorization: Bearer <access_token>`. It lasts 15 minutes; get a new one when it expires.
   - The helper script fetches a token on every call, from the saved login or the environment variables.
   - Your ESP customer is taken from the key; no call takes a customer parameter.
5. **Revoking a key.** Revoke a key in ESP API Hub when it is no longer needed or may have leaked. It stops working
   at once; any tokens already issued expire within 15 minutes.

**Where it works:**
- Coding agents and terminals that run on your machine or CI (for example Claude Code, Cursor or Codex) read the
  environment variables directly.
- Chat apps whose code runs in a hosted sandbox may not be able to reach `partner-api.printesp.co.uk` or hold
  secrets safely. Use them to write and check order JSON, and send it from your own machine or system.

## 1. Read the catalog first

`GET /api/external/v1/catalog` (`python scripts/esp_api.py get /api/external/v1/catalog`) returns:

- `products`: valid `productName` values, which are ESP product groups. Matching ignores case and spaces.
- `yourProducts`: SKUs ESP has set up for you (`skuCode`), and the ESP product each becomes. A SKU only chooses
  the product; still send the specifications.
- `components`: `Text`, `Cover`. A single-part item is one `Text`; only books and booklets add a `Cover`.
- `papers`: paper names, with type, gsm and thickness in microns (`microns`, when known), for `productSpecs.paper`.
- `shipping`: your shipping aliases, for `deliveryCanonicalUri`.

## 2. Artwork

Each component needs one print-ready PDF in `artworkUrl`. It can take either of these forms:

- **A public https URL** that ESP can fetch with a plain GET. No credentials in the URL, no redirects, and the
  host must be public.
- **An uploaded file:** `esp-file://{fileId}`. Upload the file first:
  - **Helper script:** `python scripts/esp_api.py upload artwork.pdf` prints the `artworkUrl` to use.
  - **Small files:** `POST /api/external/v1/files` (multipart, field `file`) returns `{ "fileId": ... }`.
  - **Large files:**
    1. `POST /api/external/v1/files/upload-grant` with `{ "fileName": "a.pdf", "sizeBytes": 123 }`. It returns
       `fileId` and `uploadUrl`.
    2. Send the raw bytes with no auth header: `curl -T a.pdf "<uploadUrl>"`.

A flyer, poster or business card has one PDF, on its `Text` component. A book has two PDFs: the inside pages on
the `Text` component, and the cover spread on the `Cover` component.

## 3. The order

`POST /api/external/v1/jobs` with `Content-Type: application/json` and the body `{ "order": { … } }`.
Use the helper script to call it:
- `validate order.json` checks the order and creates nothing.
- `submit order.json` creates the order.

An order has one or more **jobs**. A job is one product line. It has one or more **components** (`Text` and,
for books and booklets, `Cover`), each with its own artwork and specifications, and one or more **deliveries**.

### Order fields

| Field | Required | Notes |
|---|---|---|
| `orderReference` | yes | 1–80 characters: letters, digits, `.`, `_` or `-`, starting with a letter or digit. Your key for this order; ESP stores it in upper case. |
| `customerCode` | yes | Your ESP customer code, as given to you by ESP. |
| `currency` | yes | `GBP`. |
| `requiredDate` | no | `YYYY-MM-DD`: the despatch date you need. |
| `serviceLevel` | no | `Standard` (default) or `Express`. |
| `description` | no | Up to 500 characters; a note for ESP. |
| `jobs` | yes | 1–200 jobs. |

### Job fields

| Field | Required | Notes |
|---|---|---|
| `description` | yes | Up to 200 characters, unique within the order, e.g. `"Spring flyer A5"`. |
| `productName` or `skuCode` | yes | `productName` from `catalog.products`, or one of your SKUs from `catalog.yourProducts`. |
| `quantity` | yes | Number of copies, at least 1. |
| `title`, `author` | no | For books. |
| `productionDays` | no | Working days. ESP works it out if you leave it out. |
| `jobPricing` | no | The price agreed with ESP: `{ "productionPrice": 45.00, "deliveryPrice": 6.50 }`, in the order `currency`, excluding VAT. See "Prices" below. |
| `components` | yes | `Text`, plus `Cover` for a book or booklet; each type at most once. See below. |
| `deliveries` | yes | At least one. See below. |

### Prices

- Put the price you agreed with ESP for each job in `jobPricing`:
  - `productionPrice`: the print price for the whole quantity, excluding delivery.
  - `deliveryPrice`: optional, the agreed delivery charge.
- Amounts are in the order's `currency` (normally `GBP`) and exclude VAT.
- Never invent a price. Get one with `quote` (below) and send its `quoteId`, or ask the user for the price they agreed with ESP.

### Getting a price first

`POST /api/external/v1/quotes` takes the same `{ "order": { … } }` body and creates nothing. Artwork and
addresses aren't needed for a price. With the helper: `python scripts/esp_api.py quote order.json`.

- Each job comes back `priced` with `priceExVat` (at the order's `serviceLevel`) and `services` (the price,
  working days and dispatch date for each service level), or `price_on_request` with a reason.
- `totalExVat` is the sum, or `null` if any job is `price_on_request`.
- Prices are trade prices for **print only**: VAT and delivery are not included (`deliveryIncluded: false`).
- To order at the quoted prices, show the user the prices and, on their go-ahead, add the quote's
  `quoteId` to the order (`"order": { "quoteId": "Q-…", … }`) and submit within 7 days. ESP then sets each
  job's `jobPricing.productionPrice` from the quote; don't set it yourself.
- Keep the jobs as quoted. A job whose quantity, size, paper, colours, finish, binding, pages or fold has
  changed is refused with `422 quote_mismatch` (the `details` name the job): get a new quote. An unknown or
  expired quote is `quote_not_found` / `quote_expired`.
- A `503` means pricing is unavailable for now: retry later, or ask the user for the agreed price.

### Component fields

| Field | Notes |
|---|---|
| `type` | `"Text"` or `"Cover"`. A single-part item (flyer, leaflet, poster, business card) is one `Text`, never a `Cover`: ESP turns a lone `Cover` into `Text`. A book or booklet is `Text` (inside pages) plus `Cover`. |
| `artworkUrl` | Required. See [Artwork](#2-artwork). |
| `productSpecs.size` | **Finished trimmed size, as `"width x height mm"`**, e.g. `"148 x 210 mm"` for A5 portrait. Names such as `"A5"` are not understood: ESP treats them as A4. |
| `productSpecs.paper` | A name from `catalog.papers`. Include the weight, e.g. `350gsm`. Names ESP doesn't recognise come back as warnings. |
| `productSpecs.color` | Inks per side, `"front/back"`: `"4/4"` (colour both sides), `"4/0"` (colour one side), `"4/1"`, `"1/1"`, `"1/0"`. Defaults to `"4/4"`. |
| `productSpecs.lamination` | Finish, e.g. `"Matt"`, `"Gloss"`, `"Soft Touch"`, or `"None"`. On a book, usually the Cover only; on a flat item, on its Text. |
| `productSpecs.pages` | Page count. For books, the `Text` component has the inside page count. The `Cover` follows its colour: `2` pages when only the outside is printed (`4/0`), `4` when the inside is printed too (`4/4`). ESP sets the cover count from the colour, so never copy the inside page count onto it. Not needed for flat items. |
| `productSpecs.orientation` | `"Portrait"` or `"Landscape"`. |
| `productSpecs.spineWidthMm` | Spine width in mm, if you know it. Otherwise ESP works it out from the inside pages and the inside paper's thickness (`catalog.papers[].microns`): (pages ÷ 2) × thickness, plus 0.5 mm for perfect bound / PUR or 5.5 mm for case bound. |
| `processing.bindingType` | E.g. `"Saddle Stitched"`, `"Perfect Bound"`, `"Wiro"`, `"Case Bound"`. |
| `processing.foldingType` | For folded leaflets: `"Half Fold"`, `"Roll Fold"`, `"Z Fold"`, `"Gate Fold"`, `"Double Parallel Fold"` or `"Cross Fold"`. Quotes need one of these. |
| `processing.creasing` | `true` / `false`. |
| `processing.edge` | Corners or edge treatment, e.g. `"Round Corners"`. |
| `processing.preDrilledHoles`, `processing.eyelets` | E.g. `"2 holes"`. |
| `processing.spineColour`, `processing.endPaperColour`, `processing.headTailBand`, `processing.ribbon` | For case-bound books. |
| `processing.packagingType`, `processing.envelopes` | E.g. shrink-wrapping in bundles, matching envelopes. |
| `processing.fsc` | `true` for FSC-certified paper. |

How ESP uses these fields:

- **Read automatically:** `size`, the paper's type and gsm, `color` and `pages`.
- **Read by ESP staff:** everything else is stored on the job as written. Be explicit and use plain English.
- If a product needs something the fields don't cover, put it in the order or job `description` and tell ESP.

### Delivery fields

| Field | Required | Notes |
|---|---|---|
| `contactName` or `company` | one of them | |
| `addressLine1`, `city` | yes | `addressLine2`, `county` and `postcode` are optional, but give the postcode for UK addresses. |
| `country` | yes | ISO 3166-1 alpha-2, e.g. `GB`. |
| `email`, `phone` | no | Recommended: the carrier uses them. |
| `quantity` | with 2+ deliveries | Copies to this address. All delivery quantities must add up to the job quantity. |
| `deliveryCanonicalUri` | no | One of your `catalog.shipping` aliases. Leave it out for ESP's default service. |

## 4. Examples by product

Business cards and flyers, single- or double-sided, are **`Small Format`**. The other product names below are
examples; always use the exact names from your `catalog.products`. Put your
real artwork URLs, paper names and addresses in place of the placeholders. Each example is one entry of
`order.jobs`.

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

For a self-cover booklet, where the cover is the same paper as the inside, use the same paper on both components.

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

### A complete order

```json
{
  "order": {
    "orderReference": "TEST-1001",
    "customerCode": "<your ESP customer code>",
    "currency": "GBP",
    "requiredDate": "2026-12-20",
    "jobs": [
      {
        "...": "one or more jobs as above",
        "jobPricing": { "productionPrice": 45.00 }
      }
    ]
  }
}
```

## 5. Responses

| Status | Meaning |
|---|---|
| `202` | Accepted: phase `received`, with a `receiptId`. ESP creates the order in the background. |
| `202` with phase `queued` | ESP was briefly unreachable, so the order was queued. It is replayed automatically; don't resend it. |
| `200` with `replayed: true` | Same reference and same content as before. Nothing new was created. |
| `200` with phase `validated` | Returned for `validateOnly=true`: the order is valid. Nothing was written. |
| `400 invalid_request` / `invalid_json` / `body_required` | The body's format is wrong. `details[]` lists every problem with its path, e.g. `order.jobs[0].quantity`. |
| `400 invalid_order` | A business rule failed (product, artwork, delivery…). Read `details[]`. |
| `409 order_reference_in_use` | The reference was used before for different content, or by another channel. Use a new reference. |
| `415 unsupported_media_type` | The request wasn't JSON. Send `Content-Type: application/json`. |
| `401` / `403` | The token is missing or has expired, or the key lacks the scope needed. |

Errors always use the envelope `{ "code", "message", "details": [ { "field", "message" } ], "warnings"? }`.

**Warnings are not errors.** They flag:
- unknown fields, with a "Did you mean …?" suggestion;
- names ESP doesn't recognise, such as paper names.

Fix them before going live: an unknown field is ignored, and an unknown paper is matched by hand.

## 6. Follow the order

`GET /api/external/v1/jobs/{orderReference}` returns:
- `phase` and ESP `status`;
- intake details: if `intake.error` is set, read it, fix the order and resubmit;
- production progress for each component;
- `deliveries[]` with `carrier`, `trackingNumber` and `trackingUrl`;
- `files[]`, with artwork download links;
- `timeline`.

`GET /api/external/v1/jobs?phase=&limit=&cursor=` lists your jobs, newest first.

**Phases to know:**
- `needs_attention`: ESP could not create the order, for example because the artwork could not be fetched or was
  not a PDF. The reference is free again, so fix the problem and resubmit.
- `on_hold` with `intake.sandbox: true`: a sandbox order. It is never produced.

**Changing or cancelling:** possible until production starts. `GET` the job first: its `allowedActions` include
`"update"` and `"cancel"` while it can still be changed.
- **Update:** `PUT /api/external/v1/jobs/{orderReference}` with the whole order again, changed, and the same
  `orderReference`. `202 update_accepted`: ESP applies it in the background, then `GET` the job: if
  `intake.status` is `Failed`, the update was refused (`intake.error` says why) and the order is unchanged.
  `200 unchanged`: it was already the current version.
- **Cancel:** `POST /api/external/v1/jobs/{orderReference}/cancel`. Irreversible: confirm with the user first.
- **Refusals:** `409 not_updatable` / `not_cancellable` once production has started (contact ESP support);
  `409 order_busy` while the previous version is still being processed (wait a minute); `409 wrong_environment`:
  sandbox keys change sandbox orders only, live keys live orders only.
- Never change a live order unless the user explicitly asks for that order to be changed.

## 7. Webhooks (optional)

Set up a webhook in ESP API Hub, or with `POST /api/external/v1/webhooks { "url": "https://…" }`. The `secret` is
returned once; store it like the API secret.

**Events:**
- `job.created`
- `job.status_changed`
- `job.tracking_added`
- `job.intake_failed`
- `ping`, sent by the test button

**Headers:** every request carries `X-ESP-Event`, `X-ESP-Event-Id` and `X-ESP-Signature: t={unix},v1={hex}`.

**Verifying a request:**
- Compute `hex(HMAC-SHA256(secret, "{t}.{raw body}"))` and compare it with `v1` in constant time.
- Reject an old `t`.
- De-duplicate on `X-ESP-Event-Id`: a retry resends the same id.
- Answer `2xx` quickly. Failed deliveries are retried with backoff.

A new webhook's first run only records the current state; you get events for changes after that.

## Debugging checklist

- **`400 invalid_request` on `order.customerCode`:** add your ESP customer code to the order.
- **Token refused or `401`:**
  - check that `ESP_CLIENT_ID` and `ESP_CLIENT_SECRET` are set and belong to the same key;
  - check that the key isn't revoked;
  - a token lasts 15 minutes, so get a new one.
- **`400 invalid_order` on `productName`:** use a name exactly as it appears in `catalog.products`, or your SKU in
  `skuCode`.
- **Size printed wrong:** use `"width x height mm"`, never `"A5"` or `"A4"`.
- **Artwork errors:**
  - a URL must be public https, reachable without a login, and return a PDF;
  - an uploaded file must have finished uploading and be a PDF.
- **`409` on resubmit:** you changed the order but kept the reference. Use a new reference.
- **Stuck in `received` for more than a few minutes:** check `GET jobs/{ref}` for `intake.error`, then contact ESP
  with the `orderReference` and `receiptId`.
