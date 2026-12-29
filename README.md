# LuxeVista Telegram shop bot

Le parcours client et les modèles de publication sont en darija marocaine, écrite en caractères arabes. À l’étape facultative des détails, le client voit trois choix : **🎤 نصيفط ڤوكال**, **✍️ نكتب التفاصيل**, **⏭ ندوز بلا تفاصيل**. Après un choix, les anciens boutons sont retirés et seule la consigne correspondante s’affiche, avec une possibilité de changer de méthode ou de passer. Après réception, un récapitulatif propose **✅ نكملو** ; le menu de choix ne revient que sur demande du client. Le bouton vocal explique comment utiliser le microphone de Telegram ; maintenir le bouton du bot ne peut pas enregistrer un vocal. Texte et audio peuvent être envoyés directement et combinés avant confirmation.

Après une mise à jour, redémarrez le bot avec `python bot.py`. Pour appliquer les nouveaux libellés aux publications existantes, utilisez `/edit p0001` (en remplaçant le code par celui du produit), ou `/edit` suivi du lien du message publié. Les noms de marque et le contenu des produits saisi par le vendeur restent tels qu’enregistrés.

Le lien **💬 تقدر حتى تتاصل بينا فالواتساب** ouvre le numéro `212781209365` avec un brouillon en darija : produit et prix sur les fiches et publications ; quantité, coordonnées et détails déjà saisis dans le parcours privé ; numéro de commande après validation. Le client choisit de l’envoyer dans WhatsApp. Aucun vocal n’est transféré automatiquement et aucune coordonnée client n’est ajoutée aux publications du canal.

This bot supports a small product catalog, a private order form, SQLite order storage, an admin alert, `/orders`, tracked product links, and channel posts with a styled **Order now** caption link. It uses Python 3.10+ and the standard library. No hosting is needed to try it on your own computer; keep the process running to receive orders.

## Set up (Windows PowerShell)

For a **new clone only**, create the local files if they do not already exist:

```powershell
if (-not (Test-Path -LiteralPath .env)) {
    Copy-Item -LiteralPath .env.template -Destination .env
}
if (-not (Test-Path -LiteralPath products.json)) {
    Copy-Item -LiteralPath products.example.json -Destination products.json
}
```

Fill in the placeholders in your local `.env` privately before starting. The sample catalog is empty; import your products through the bot. No pip installation is needed. `.env`, legacy `.env.example` files, the live catalog, and SQLite files are deliberately ignored by Git. The bot creates its database on first start; keep your existing database when updating an installation.

1. In Telegram, open [@BotFather](https://t.me/BotFather), send `/newbot`, and save the new bot's token privately.
2. Keep your existing `.env` beside `bot.py`, with `BOT_TOKEN`, `ADMIN_CHAT_ID`, and `CHANNEL_ID`. For a new installation only, create this file privately. **Never overwrite existing configuration, `products.json`, or `orders.sqlite3` with examples. Do not send your token in chat or commit `.env`.**
3. Run these PowerShell commands:

   ```powershell
   python bot.py
   ```

4. Open your new bot in Telegram and send `/id` in a private chat. Copy the numeric chat ID into `.env` as `ADMIN_CHAT_ID`. Stop the bot with Ctrl+C.
5. Start or restart it yourself; the bot automatically reads `.env`:

   ```powershell
   python bot.py
   ```

6. In your private chat with the bot, send `/link bv001 channel`. Put the returned link in the caption of the corresponding product post in your channel. Test the entire flow yourself before posting the link publicly. For an ad, create a separate source, e.g. `/link bv001 tgad1`.

## Publish a product with an Order now link

1. Add `CHANNEL_ID=@YourChannelUsername` to `.env` (for a private channel, use its numeric chat ID instead). Restart the bot after changing `.env`.
2. Add your bot as an **administrator** of the channel with **Post Messages** permission. This is necessary for it to publish posts.
3. From the configured admin's private chat, send a photo or several photos together as one album. Start its caption with the product name and include one clear whole-DH price. The bot imports the product and returns an automatic SKU such as `p0001`.
4. **Reply to the original photo or any photo in its album** with `/preview`. The SKU is inferred from the import; an explicit SKU is also supported, e.g. `/preview p0001`.
5. Reply to the original photo or album with `/publish`. The styled **Order now** text in the caption links to the product. Albums keep their grouping and photo order, with the caption on the first photo. No separate button message is created. Duplicate publication is prevented.
6. Tap the caption link and complete a test order, including a text description and/or voice message. Check the admin chat for the saved order and playable audio.

The LuxeVista layout includes its brand header, bold product name, description, linked price with a gold accent, 10-piece minimum, divider, and bold Order now link. Arabic and emoji use Telegram UTF-16 entity offsets. Shorten the description if the caption exceeds Telegram's limit.

Existing channel posts are not automatically changed. After restarting the bot, use `/edit SKU` to update recorded posts in place and remove their buttons. Existing separate album button messages are converted to linked text; they are not deleted. Albums without separate messages need only their caption updated. For a manually published post, use `/edit TELEGRAM_POST_LINK`. `/preview` lets you inspect the layout privately.

You can also edit `products.json` to set the SKU, name, description, and **unit price**. The bot reloads the catalog before processing private messages, callbacks, and queued notifications, removing stale import mappings. Deleted SKU gaps can be reused unless reserved by published posts, saved/deleted orders, generated links, or stock/notification setup. Replace `bv001` with your actual SKU in `/link`. Delivery charges need manual confirmation. Stock is managed using `/stock`, as described below.

## Commands

| Command | Use |
| --- | --- |
| `/start` | Open the product catalog. |
| `/basket` | Open your cart: change quantities, remove models, add more, or order. |
| `/id` | Show your own chat ID for configuration. |
| `/cancel` | Cancel the active form. |
| `/admin` | Owner/team: open the private admin panel. |
| `/products` | Owner/team: browse and edit products, stock and categories. |
| `/addproduct` | Owner/team: instructions for adding a product by photo or album. |
| `/sales` | Owner/team: all-time counts and product values by current order status. |
| `/sales today` or `/sales month` | Owner/team: report for orders placed during this UTC day/month. |
| `/team` | Main admin only: list team members and access instructions. |
| `/team add CHAT_ID` or `/team remove CHAT_ID` | Main admin only: grant or revoke teammate access. |
| `/link SKU source` | Admin: create a product link with a source label. |
| `/orders` | Customer: show their own 10 most recent orders. Admin: show the latest 10 orders across customers. |
| `/orders 2` | Show the next page of older orders; the same ownership restrictions apply on every page. |
| `/confirm 2` | Owner/team: confirm order #2 and send its customer a Darija confirmation. |
| `/delete 2` | Main admin only: permanently delete order #2. Other orders keep their numbers. |
| `/preview SKU` | Admin: reply to a prepared product post to preview it with an order link. |
| `/publish SKU` | Admin: reply to a prepared product post to publish it in the channel. |
| `/edit SKU` | Owner/team: update all recorded posts for this product in the configured channel, using its saved catalog details. No reply needed. |
| `/pin-pannel` or `/pin_panel` | Owner/team: publish, update and pin the cart message in the channel. |
| `/update-pannel` or `/update_panel` | Owner/team: update every recorded channel post with the current layout and cart buttons. Runs in the background and reports when finished. |
| `/update-pannel-target LINK` | Owner/team: same as `/edit LINK`, for up to 10 links at once. Also accepts `SKU LINK`. `/update_panel_target` works too. |
| `/edit TELEGRAM_POST_LINK` | Owner/team: read a channel product post, import it under an automatic SKU, and apply LuxeVista formatting in place. Works for supported posts published manually too. |
| `/edit SKU TELEGRAM_POST_LINK` | Owner/team: repair a single publication's caption reference and edit the actual post. Use Copy Link on the album photo carrying the caption. |
| `/stock SKU` | Admin: see the current stock quantity, or whether stock is not tracked yet. |
| `/stock SKU 50` | Admin: set the quantity available for sale to 50 (not add 50), excluding pieces already reserved by orders. With 1-9 left, customers can only add it to a mixed cart; 0 is sold out. |
| `/category SKU women collections` | Admin: replace the product's categories. Set these before first publication. |
| `/category SKU` | Admin: see categories. `/category SKU none` clears them. |
| `/announce SKU` | Admin: queue a new-arrival alert without publishing a channel post; once per SKU. |
| `/notifications` or `/arrivals` | Customer: choose new-arrival categories, All arrivals, and manage restock requests. |
| `/notifications off` | Stop all arrival/restock alerts, including pending deliveries, for your own account. |

Orders are stored in `orders.sqlite3` in this folder unless `BOT_DB_PATH` is set. Back up this file because it contains customer names, addresses, and phone numbers. Keep `.env` and `orders.sqlite3` private. A buyer must open the bot and press Start before it can take an order. Only one running copy of this polling bot should use the token at a time.

## Customer history and conversation cleanup

Opening a product's Order now link or selecting it in the catalog shows its recorded photo or complete photo album in the customer's private chat, followed by current product details and the order button. Album photos retain their original order and grouping. Existing publication/import records are reused, including older channel posts, without republishing anything. Photos remain in the chat after checkout cleanup so the customer can refer back to the product. If media cannot be loaded, the bot explains this and still allows checkout; catalog-only products without recorded media continue to show text details.

Every product card has two choices:

- **🛍 طلب دابا** orders that model alone: quantity (10-1000) -> delivery details -> optional note -> review -> confirm.
- **🧺 زيد للسلة** adds it to a cart. The customer types a quantity from 1, adds other models, then taps **🛍 طلب دابا** once in the cart. The 10-piece minimum applies to the whole cart, with up to 20 models and 1000 pieces. Delivery details, text and voice notes, review, and stock reservation work the same way, and the seller receives one order listing every model.

The cart survives `/cancel` and restarts, and is emptied when its order is confirmed. Adding to the cart does not reserve stock; confirming does. A direct order leaves the cart untouched. WhatsApp drafts list the first five models of a large cart and the full total. **Choosing products inside the channel.** Photo, video and text posts have cart buttons: **➖ 1**, **➕ 1**, **➕ 5**, **🧺 السلة ديالي** and **🛍 طلب دابا**. The first four keep the customer in the channel and answer with a popup only they can see. Telegram shows the same buttons to everyone, so a personal count cannot be displayed on the post itself. **🛍 طلب دابا** opens the bot with the filled cart, or the product card if the cart is empty. Stock limits are checked on each tap; pieces are reserved only at confirmation. A tap that reached the bot too late to answer is not counted, because the customer never saw a result.

Telegram albums cannot have buttons. A new album is followed by a short message carrying them. Albums already in the channel keep the **🧺 زيد للسلة** caption link, which opens the bot and uses the same cart.

Send `/pin-pannel` to publish and pin one message explaining the cart, with the cart and order buttons. Sending it again updates the same message. The bot needs permission to post, edit and pin messages in the channel.

New posts get the buttons automatically. For existing posts, send `/update-pannel` once. The bot edits every post it has on record in the configured channel, one product about every 3 seconds, while customers can keep ordering. It respects Telegram's rate limits, resumes after a restart, and then reports how many posts were updated and which products had a problem. Nothing is reposted or deleted and no alerts are sent. Telegram does not let bots list a channel's history, so the bot only knows posts it published or imported.

**Products whose post was not found.** If the recorded message is gone, the bot first tries the channel post the product was originally imported from. A deleted old copy or button message is ignored when another post of the same product was updated. The remaining products are all listed by code and name. If such a post still exists in the channel, **forward it to the bot** (for an album, include the photo carrying the text): the bot recognises the product from its order link, or from its text among the missing products, links the post and updates it. If several missing products share the same name and price, use `/edit SKU TELEGRAM_POST_LINK`. Nothing is republished automatically.

The description accepts up to 1000 characters, one Telegram voice message or audio file, or both text and audio. Customers can specify colors or other preferences, skip this step, edit it from review, or clear it. Sending new text replaces the text; new audio replaces the audio. Notes are specific to the order and are never reused from a customer's previous order.

The admin receives the description on the order card and the audio as a playable message labeled with the order number. Admin/team order cards include **Play order audio** for later replay, including after a restart. Playback requires current admin access. The database stores the audio file ID for reuse through Telegram's [sendVoice](https://core.telegram.org/bots/api#sendvoice) or [sendAudio](https://core.telegram.org/bots/api#sendaudio). If audio delivery fails, the order stays saved and the admin can replay it from `/orders`. Database columns are added automatically on restart; existing orders are preserved.

Confirmed orders reserve stock automatically. Delivery is excluded from totals.

After quantity selection, returning customers see their name, phone, city, and address from their latest saved order for the same Telegram account. They can continue with these details or edit just one field at a time. Missing or invalid details are requested before the final review. New customers complete the usual form, and everyone can edit delivery details from the review screen. Arabic guidance explains that reuse does not submit an order: final confirmation is still required. Edited details become available for future orders only after the new order is submitted; cancellation leaves previous orders unchanged. No extra profile database is created, and historical order details are preserved. If all of a customer's orders are permanently deleted, they enter their details again.

After the customer confirms, the order is saved and the admin is notified. A confirmation remains in the customer's chat with the order number and an instruction to send `/orders`. The bot then removes the tracked product-selection and form messages, including the customer's text answers and validation prompts. Saved orders, admin notifications, imported photos, and unrelated chat history are preserved. Cancellation does not delete the conversation.

Ownership is checked using the private Telegram chat ID, never a customer name, phone number, or ID supplied in the command. Existing orders are included. Customers can only see orders placed from their own Telegram account; the configured admin retains access to all orders.

Cleanup tracking persists in an additional table created automatically on your next start. No existing order or product is replaced. Messages from before this update were not tracked. [Telegram deletion limits](https://core.telegram.org/bots/api#deletemessage), including the 48-hour limit, can leave some messages visible. Cleanup errors do not undo saved orders.

## Delete an order (admin only)

In your private admin chat, send `/orders` to find the order number, then `/delete 2` to permanently remove order #2. It disappears from both admin and customer order history. Customers cannot delete orders.

Order numbers are permanent. Deleting #2 from #1, #2, #3 leaves #1 and #3, and the next new order is #4. A deleted number is never reused, even after a restart or after deleting every order. Repeating `/delete 2` reports that the order does not exist; it cannot delete a different one. Invalid or missing order numbers leave everything unchanged.

Older versions renumbered orders after each deletion, so confirmations sent before this update may show a number that no longer matches. Orders keep the number they have at the time of the update. Deleting an order does not remove its product or release its SKU for reuse. Deletion and SKU reservation happen in one database transaction.

## Telegram admin panel and team access

Start the bot yourself as usual with `python bot.py`, then send `/admin` in your private chat. The panel offers Orders, New orders, Products & stock, Add product, and Sales totals. The main admin also has Team access. It is unavailable in group chats and to ordinary customers; every action checks current access, including buttons and unfinished edits.

`ADMIN_CHAT_ID` in your existing `.env` remains the main admin. To add a teammate, have them open the bot and send `/id`, then send `/team add THEIR_NUMERIC_ID` from your main admin account. `/team remove THEIR_NUMERIC_ID` immediately revokes access, including existing buttons and unfinished edits. Team membership survives restarts without changing `.env`. Only the main admin can manage access or use permanent `/delete`.

Teammates can view all customer orders, update statuses, import/edit products, manage stock/categories, create links, publish products, and queue arrival announcements. New order alerts continue to go to the main admin; teammates open `/admin` or `/orders` to manage them. Ordinary customers retain access only to their own `/orders`, without admin buttons.

**Order status:** new order alerts and admin/team `/orders` results include Confirmed, Shipped, Delivered, Cancelled, and Reopen buttons. The panel also filters and pages through orders by status. Cancellation changes the status and keeps the order in history; it does not delete it. You can correct a status using the latest card. Cancelling an order before it ships returns its reserved pieces to stock; reopening it reserves them again, or is refused if there are not enough left. Customers see their current status through `/orders`. Confirming through the Confirmed button or `/confirm ORDER_NUMBER` also sends the customer a Darija confirmation with their order number, product, quantity, saved product total, and `/orders` instructions. Marking an order Shipped or Delivered sends the customer a similar Darija message. Repeated taps and outdated buttons do not resend; changing the status away and back sends a fresh message. Cancelled and Reopen send nothing. If a message fails, the status is kept and the bot retries for about an hour, including after a restart, then tells the admin who changed the status and gives the customer's phone number. Customers who blocked the bot are reported immediately without retries. A newer status replaces a message still waiting. A timeout after Telegram accepted a message can rarely cause a duplicate.

Buttons use an internal permanent reference, so they always act on their own order. A deleted order's buttons stop working. An outdated button cannot overwrite a newer status change; the bot returns a fresh card instead. Status changes record the acting admin and time in SQLite. Existing orders are upgraded automatically on your next start without changing their original details. Old alerts sent before this update have no buttons; open `/orders` to get new cards.

**Products:** open Products & stock, choose a product, then tap Edit name, Edit price, Edit description, Set stock, or Set categories. Send the new value as your next text message. `/cancel`, `/start`, or navigating elsewhere in the panel stops the pending edit. Names allow 1–100 characters, descriptions up to 950, and prices/stock whole numbers from 0 to 999999. Use `-` to clear a description or `none` to clear categories. A conflicting catalog/stock change while editing requires reopening the editor, protecting edits made by another teammate or in `products.json`.

Add product uses the same photo/album import flow and automatic SKU protection as before. Catalog edits keep the SKU and extra product fields, and preserve other products and saved order prices. After saving a name, price, or description in `/products`, send `/edit SKU` (for example `/edit p0003`) to apply the current catalog details to existing channel posts. This updates all recorded publications for that SKU in the configured `CHANNEL_ID`, including posts published by teammates. Single-photo captions are edited in place and their buttons cleared. Albums update their first caption and convert any existing separate button message to linked text. Photos, message IDs, and post positions are preserved; no posts are deleted or republished, and no arrival announcements are queued. Original import captions are not changed.

Repeated `/edit` is safe when the content is already current. If a message was deleted, permissions were lost, or a network request failed, the bot reports partial results; retry `/edit SKU` after resolving the issue. Older albums with no saved button message receive caption updates only; no extra message is needed. Changing `CHANNEL_ID` to a different identifier also requires matching saved publication records.

If the saved caption reference is wrong but the actual post still exists, use its Telegram Copy Link URL: `/edit p0003 https://t.me/yourchannel/872`. Public and private (`https://t.me/c/.../...`) post links are supported. The bot verifies that the link belongs to the configured channel, requires exactly one recorded publication for that product, and saves the corrected reference only after a successful or already-current edit. Future `/edit SKU` calls then use the repaired caption reference. It does not recreate deleted posts, replace album media records, or repair a missing separate button message.

**Import and format any existing product post by link:** send `/edit https://t.me/yourchannel/713` in the private admin chat. No SKU is required. The bot must be an administrator with **Edit Messages** enabled in the configured channel. It forwards a private copy to the requesting admin to read the original content, extracts the name, description and a single unambiguous whole-DH price, assigns an automatic SKU, saves the catalog product, and edits the original message using the current LuxeVista layout. It does not delete or republish the product post. Supported posts are photos, videos and text. Posts without a clear price, inaccessible/deleted posts, and posts protected from forwarding cannot be imported this way. When several different DH amounts appear (for example price plus delivery), clarify the original price before retrying.

For an album, copy the link of the photo carrying its caption. The other album photos stay as they are; the Bot API does not enumerate the album from that single link, so a newly imported product's private preview uses the selected photo. The Order now link is embedded in the caption. Text and standalone photo/video posts also use a text link, with any previous button removed.

Repeating the same link reuses its SKU and applies the current saved catalog details. Change those details in `/products` first if needed. Known bot publications also reuse their existing SKU. If the catalog was saved but a Telegram edit failed, the bot reports this and retrying the same link resumes without creating a second product. The original message and the catalog cannot be updated in a single atomic transaction; a failed Telegram edit can leave a saved product awaiting its post update. Link imports do not queue arrival notifications. Keep `channel_posts.py` alongside the other Python modules when deploying.

Future previews/publications use the latest catalog name, price, and description. If the name or price changes during checkout, the customer must review and confirm the latest summary before the order is saved. Raising stock from below 10 to 10 or more through the panel triggers the existing opt-in restock alerts.

**Sales totals:** `/sales` and the panel show order counts, unit counts, and product value for each current status. Delivered order value is shown separately from new, confirmed, shipped, and cancelled orders. Reports use the price saved on each order, not today's catalog price. Today/month filter by the order's placement date in UTC, not its delivery date. Delivery fees, costs, payment collection and profit are not tracked. Permanently deleted orders are excluded from totals.

Keep `admin_panel.py` and `shop_updates.py` beside `bot.py`. Both use only Python's standard library.

## Stock and opt-in alerts

When a customer confirms an order, its pieces are **reserved immediately** and leave the available stock, so two customers cannot order the same last pieces. This applies only to products whose stock you have set.

- Cancelling or deleting a new or confirmed order returns its pieces once. This can trigger restock alerts.
- Cancelling or deleting a shipped or delivered order returns nothing, because the goods have left. If they come back, correct the quantity with `/stock`.
- Reopening a cancelled order reserves its pieces again. If there are not enough, the order stays cancelled and the bot tells you.
- Orders placed before this update, or before you first set a product's stock, reserved nothing and never change stock.

`/stock SKU 20` sets the quantity **available for sale**. When counting your shelf, leave out pieces that belong to orders not yet shipped.

From your private admin chat:

```text
/stock p0001 0
/stock p0001 50
/stock p0001
/category p0001 women collections
```

The first command marks the product unavailable; the second sets its total available quantity to 50. Because orders start at 10 pieces, **a product with 1-9 left can only be bought in a mixed cart**. Quantities must be whole numbers from 0 to 999999. Stock is stored in `orders.sqlite3`, alongside orders, subscriptions, categories, and the delivery queue. `products.json` remains the catalog for names, descriptions, and prices. No stock quantity is guessed or added to your existing products: until you set a quantity, a product keeps its previous ordering behavior. After stock is configured, zero stock blocks ordering, stock below 10 blocks ordering that product alone, and requests above the configured quantity are rejected; stock is checked again at order confirmation.

When a product with fewer than 10 pieces left is opened from a channel link or the catalog, the bot offers **Notify me when available**. Tapping it registers one restock request for that product and account. Raising stock from **below 10 to 10 or more** queues an alert only for its waiting customers. The alert contains the product name, price, and a native order-link button. After successful delivery, that request is fulfilled; a future outage requires a new request. Customers can cancel an individual request from `/notifications`.

For arrivals, customers open `/notifications` and explicitly subscribe to **All arrivals**, **women's watches** (`women`), **men's watches** (`men`), or **new collections** (`collections`). You can also create category keys with `/category SKU summer_2026`; these become choices in the menu. A product can have up to five categories. Keys use lowercase letters, digits, underscores or hyphens, start with a letter, and have at most 24 characters. `all` is reserved for All arrivals; `none` clears a product's categories.

Import the product as usual, set its stock and categories, then reply to its original photo or album with `/publish`. The first successful publication queues arrivals for customers already subscribed to a matching category or All arrivals. Overlapping subscriptions produce just one arrival alert per product/customer. Imports and previews never announce a product. Later category changes, repeat publishing, repeated `/announce`, and new subscriptions do not resend the original announcement. Existing recorded publications are treated as already announced on upgrade. `/announce SKU` is an alternative for a product that has not yet been announced; it does not post to the channel. Published products use styled Order now links inside their captions.

Subscriptions are off by default. Placing an order or opening `/notifications` does not opt a customer in. Every alert offers an **all notifications off** button and `/notifications` instructions. Opting out also cancels queued alerts. The sender rechecks consent and product availability just before delivery. Alerts for an unavailable product wait until it is available; removed products are skipped. SKUs used for stock, categories, or notification requests are reserved against automatic reuse, so old requests and links cannot move to a different watch.

Alerts are delivered while `python bot.py` is running. The queue survives restarts, sends at most one alert per second, retries temporary errors, respects Telegram's retry delay, and stops notifications to accounts that block the bot. A network timeout after Telegram accepted a message, or a crash before its delivery was recorded, can rarely cause a duplicate on retry. See [Telegram's rate-limit guidance](https://core.telegram.org/bots/faq#my-bot-is-hitting-limits-how-do-i-avoid-this). Keep `shop_updates.py` beside `bot.py`; it uses only the standard library.

## Test this update (Windows PowerShell)

1. Run the offline tests from this folder. They use temporary files and a simulated Telegram API, without reading your real `.env`, changing your real catalog/database, or starting the bot:

   ```powershell
   python -B -m unittest -v test_bot test_admin_panel test_basket test_post_edit test_channel_posts test_order_notes test_whatsapp test_reservation test_status_messages test_update_panel test_channel_cart test_missing_posts
   ```

2. Stop your running bot yourself with Ctrl+C, then start it yourself:

   ```powershell
   python bot.py
   ```

3. Using a customer account, tap **Order now** on an existing channel post and complete and confirm a test order. Check that the form messages disappear while the success message remains, and that the admin receives the order.
4. Send `/orders` from that customer account. It should show that customer's order. Use a second non-admin account and verify it cannot see the first customer's order; complete a separate test order and check each account again.
5. Send `/orders` from the admin account to verify both orders are visible. If a customer has more than 10 orders, use `/orders 2` for older ones. These live test orders are saved normally.
6. To test deletion, choose a disposable test order using the admin's `/orders`, then send `/delete NUMBER` with that order's number. Check that it is gone, the other orders kept their numbers, and each customer still sees only their own orders. Create another test order to verify it gets a new, never-used number. A customer trying `/delete NUMBER` must be refused.
7. For restock testing, choose a test product and note its current `/stock SKU`. Set `/stock SKU 0`; from customer account A open its product link and tap **Notify me when available**. Leave account B unsubscribed. Set `/stock SKU 13` as admin and wait for delivery: only A should receive an alert. Setting stock to 14 afterward should not send another restock alert. Restore the actual quantity when finished.
8. For arrivals, subscribe account A to `women` and B to `men` through `/notifications`. Import a new test product, then set `/category SKU women` and `/stock SKU 13`. Preview it first (no alert); publish it, or use `/announce SKU` to test without a channel post. Only A should receive the arrival alert. Repeating `/announce SKU` must not send it again. An All arrivals subscriber should receive one alert as well, even if also subscribed to women.
9. Send `/notifications off` from A and test another matching product: A should receive nothing. Complete an order for a product with configured stock, then check `/stock SKU` as admin: the quantity must have dropped by the ordered amount.
10. As the main admin, open `/admin`. Complete a disposable test order from a customer account, then tap Confirmed, Shipped, Delivered, Cancelled, or Reopen on the latest admin order card. Verify the customer's `/orders` shows the new status. Cancelling before shipping must return the pieces to `/stock SKU`. Retry an old status button: it should show the current order without changing its status.
11. Open Products & stock, choose a test product, edit its name/price/description, and verify the catalog. Restore its real values afterward. Test `/cancel` during an edit. Check `/sales` and its Today/This month buttons against your saved orders.
12. Test `/admin` from an ordinary customer account: access must be denied. To test team access, grant access to a trusted test account with `/team add ID`, verify operational access, then revoke it with `/team remove ID`. Previously sent admin buttons must stop working for that account. Teammates must not be able to grant access or permanently delete orders.

The bot works while `python bot.py` is running. A website dashboard can be added later if managing the shop in Telegram becomes difficult.
