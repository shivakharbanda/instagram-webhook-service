# Graph API Webhooks Samples - Complete Reference

## Purpose
A **Facebook/Meta open-source sample project** demonstrating webhook receivers for:
- Facebook Graph API Webhooks
- Instagram Subscriptions API
- Threads Webhooks

Repository: https://github.com/fbsamples/graph-api-webhooks-samples

---

## Tech Stack
| Technology | Version | Purpose |
|------------|---------|---------|
| Node.js | 0.12.7+ | Runtime |
| Express.js | ~4.13.3 | Web server |
| body-parser | ~1.20.3 | JSON parsing |
| express-x-hub | ^1.0.4 | X-Hub-Signature validation |
| Hubot | - | Chat bot integration (optional) |

---

## Project Structure
```
graph-api-webhooks-samples/
├── heroku/
│   ├── index.js          # Main webhook server
│   └── README.md
├── hubot/
│   ├── graph-api-webhooks.coffee   # Hubot integration
│   └── README.md
├── package.json
├── Procfile              # Heroku: web: node heroku/index.js
├── app.json              # Heroku app config
└── README.md
```

---

## Requirements (Instagram Webhooks)

### Access & Authentication
| Component | Instagram Login | Facebook Login | Messaging API |
|-----------|-----------------|----------------|---------------|
| Access Level | Advanced Access | Advanced Access | Advanced Access |
| Access Token | Instagram User token | Facebook User/Page token | Facebook User/Page token |
| Business Verification | Required | Required | Required |
| Base URL | `graph.instagram.com` | `graph.facebook.com` | `graph.facebook.com` |

### Limitations
- App **must be set to Live** in App Dashboard to receive notifications
- **Advanced Access** required for `comments` and `live_comments` fields
- Instagram account must be **public** to receive comment/@mention notifications
- Live media comments only sent **during broadcast**
- Account-level webhook customization **not supported** (all-or-nothing per field)
- Album IDs **not included** in notifications (use Comment ID to fetch)
- `story_insights` only shows metrics for **first 24 hours**

---

## Webhook Fields (Instagram)

### Available Fields & Required Permissions

| Field | Instagram Login Permissions | Facebook Login Permissions |
|-------|----------------------------|---------------------------|
| `comments` | `instagram_business_basic`, `instagram_business_manage_comments` | `instagram_basic`, `instagram_manage_comments`, `pages_manage_metadata`, `pages_read_engagement`, `pages_show_list` |
| `live_comments` | `instagram_business_basic`, `instagram_business_manage_comments` | `instagram_basic`, `instagram_manage_comments`, `pages_manage_metadata`, `pages_read_engagement`, `pages_show_list` |
| `mentions` | Included in comments webhook | `instagram_basic`, `instagram_manage_comments`, `pages_*` |
| `messages` | `instagram_business_basic`, `instagram_business_manage_messages` | `instagram_basic`, `instagram_manage_messages`, `pages_*` |
| `message_reactions` | `instagram_business_basic`, `instagram_business_manage_messages` | `instagram_basic`, `instagram_manage_messages`, `pages_*` |
| `messaging_seen` | `instagram_business_basic`, `instagram_business_manage_messages` | `instagram_basic`, `instagram_manage_messages`, `pages_*` |
| `messaging_postbacks` | `instagram_business_basic`, `instagram_business_manage_messages` | `instagram_basic`, `instagram_manage_messages`, `pages_*` |
| `messaging_referral` | `instagram_business_basic`, `instagram_business_manage_messages` | `instagram_basic`, `instagram_manage_messages`, `pages_*` |
| `messaging_handover` | `instagram_business_basic`, `instagram_business_manage_messages` | `instagram_basic`, `instagram_manage_messages`, `pages_*` |
| `messaging_optins` | `instagram_business_basic`, `instagram_business_manage_messages` | - |
| `standby` | `instagram_business_basic`, `instagram_business_manage_messages` | `instagram_basic`, `instagram_manage_messages`, `pages_*` |
| `story_insights` | - | `instagram_basic`, `instagram_manage_insights`, `pages_*` |

---

## Key File: `heroku/index.js`

### Endpoints

| Endpoint | Method | Purpose |
|----------|--------|---------|
| `/` | GET | Dashboard - displays all received webhook updates |
| `/facebook` | GET | Webhook verification |
| `/facebook` | POST | Receives Facebook events |
| `/instagram` | GET | Webhook verification |
| `/instagram` | POST | Receives Instagram events |
| `/threads` | GET | Webhook verification |
| `/threads` | POST | Receives Threads events |
| `/privacy` | GET | Privacy policy page |

### Environment Variables
| Variable | Purpose | Default |
|----------|---------|---------|
| `PORT` | Server port | 5000 |
| `APP_SECRET` | Webhook signature secret (from App Dashboard > Basic) | *required* |
| `TOKEN` | Verification token (you define this) | 'token' |

---

## Webhook Flow

### Step 1: Verification Request (GET)

When you configure webhooks in App Dashboard, Meta sends a verification request:

```
GET https://your-domain.com/instagram?hub.mode=subscribe&hub.challenge=1158201444&hub.verify_token=meatyhamhock
```

| Parameter | Example | Description |
|-----------|---------|-------------|
| `hub.mode` | `subscribe` | Always set to "subscribe" |
| `hub.challenge` | `1158201444` | Integer you must return |
| `hub.verify_token` | `meatyhamhock` | Must match your TOKEN env var |

**Your server must:**
1. Verify `hub.verify_token` matches your configured token
2. Respond with the `hub.challenge` value

```javascript
app.get('/instagram', (req, res) => {
    if (req.query['hub.mode'] === 'subscribe' &&
        req.query['hub.verify_token'] === TOKEN) {
        res.send(req.query['hub.challenge']);
    } else {
        res.sendStatus(400);
    }
});
```

### Step 2: Event Notifications (POST)

When events occur, Meta sends POST requests with JSON payloads:

```http
POST /instagram HTTPS/1.1
Host: your-domain.com
Content-Type: application/json
X-Hub-Signature-256: sha256={super-long-SHA256-signature}

{
  "object": "instagram",
  "entry": [
    {
      "id": "10210299214172187",
      "time": 1520383571,
      "changes": [
        {
          "field": "comments",
          "value": {
            "id": "17858897976611048",
            "text": "This is a comment"
          }
        }
      ]
    }
  ]
}
```

### Payload Structure

| Property | Type | Description |
|----------|------|-------------|
| `object` | string | Object type (e.g., `instagram`, `page`) |
| `entry` | array | Array of change objects (may be batched) |
| `entry[].id` | string | Object ID |
| `entry[].time` | int | UNIX timestamp when notification was sent |
| `entry[].changes` | array | Array of field changes with new values |
| `entry[].changed_fields` | array | Field names only (if "Include Values" disabled) |

---

## Security: Signature Validation

### X-Hub-Signature-256 (Recommended)
Meta signs payloads with **SHA256** and includes signature in header:

```
X-Hub-Signature-256: sha256=a]182b72f8c034cb2f71fc5b093a3b11a1f92f9850dfe3...
```

**Validation process:**
1. Generate SHA256 HMAC using payload + `APP_SECRET`
2. Compare with header value (after `sha256=`)
3. If match, payload is genuine

```javascript
const crypto = require('crypto');

function verifySignature(payload, signature, appSecret) {
    const expectedSignature = crypto
        .createHmac('sha256', appSecret)
        .update(payload, 'utf-8')
        .digest('hex');
    return `sha256=${expectedSignature}` === signature;
}
```

### X-Hub-Signature (Legacy - SHA1)
The sample app uses SHA1 via `express-x-hub`:

```javascript
app.use(xhub({ algorithm: 'sha1', secret: APP_SECRET }));

app.post('/instagram', (req, res) => {
    if (req.isXHubValid()) {
        // Process webhook
        res.sendStatus(200);
    } else {
        res.sendStatus(401);
    }
});
```

---

## Enable Subscriptions via API

After setting up your endpoint, enable subscriptions for an Instagram account:

```bash
curl -X POST \
  "https://graph.instagram.com/v24.0/{INSTAGRAM_ACCOUNT_ID}/subscribed_apps" \
  -d "subscribed_fields=comments,messages" \
  -d "access_token={ACCESS_TOKEN}"
```

**Success response:**
```json
{ "success": true }
```

---

## Event Delivery

### Batching & Frequency
- Events are batched with **max 1000 updates** per request
- Batching is **not guaranteed** - handle each webhook individually
- Your server should handle **deduplication**

### Retry Logic
| Attempt | Timing |
|---------|--------|
| 1st | Immediate retry on failure |
| 2nd-nth | Decreasing frequency over 36 hours |
| Final | Dropped after 36 hours if unacknowledged |

### Required Response
Always respond with **`200 OK`** to acknowledge receipt.

---

## mTLS (Mutual TLS) - Optional

For enhanced security, enable mTLS to verify Meta's identity:

### Client Certificate Details
- **Signed by:** DigiCert SHA2 High Assurance Server CA
- **Root CA:** DigiCert High Assurance EV Root CA
- **Common Name:** `client.webhooks.fbclientcerts.com`

### Nginx Configuration
```nginx
ssl_verify_client       on;
ssl_client_certificate  /etc/ssl/certs/DigiCert_High_Assurance_EV_Root_CA.pem;
ssl_verify_depth        3;

if ($ssl_client_s_dn ~ "CN=client.webhooks.fbclientcerts.com") {
    return 200 "$ssl_client_s_dn";
}
```

### AWS ALB Configuration
1. Download intermediate cert to S3
2. Configure HTTPS listener with mTLS trust store
3. Verify CN from `X-Amzn-Mtls-Clientcert-Subject` header

---

## Testing Your Setup

1. **Dashboard Test:** In App Dashboard > Webhooks, click "Test" for any field
2. **Send Test Message:** Message your Instagram professional account
3. **Verify Receipt:** Check your endpoint's dashboard or logs

Expected test notification for messages:
```json
{
  "messaging": [{
    "recipient": { "id": "<YOUR_INSTAGRAM_SCOPED_ID>" },
    "is_echo": true,
    "is_self": true
  }]
}
```

---

## Data Storage (Sample App)

**In-memory only** - events stored in `received_updates` array:
```javascript
var received_updates = [];

// On webhook receipt:
received_updates.unshift(req.body);

// Dashboard displays:
JSON.stringify(received_updates, null, 2)
```
*Note: Data lost on restart - for demo purposes only. Use a database in production.*

---

## Hubot Integration (`hubot/graph-api-webhooks.coffee`)

Alternative implementation for chat bot notifications:
- Posts to configured chat room when events arrive
- Fetches additional data via Graph API
- Example: "New post on Facebook Page X" with link

**Additional env vars needed:**
- `FACEBOOK_APP_ACCESS_TOKEN`
- `REAL_TIME_ROOM`
- `WAIT_MINUTES`

---

## Deployment (Heroku)

1. Use one-click deploy button or push to Heroku
2. Set config vars:
   - `APP_SECRET` - From App Dashboard > Settings > Basic
   - `TOKEN` - Any string you choose (used for verification)
3. Set callback URLs in Meta Developer Console:
   - `https://<app>.herokuapp.com/facebook`
   - `https://<app>.herokuapp.com/instagram`
   - `https://<app>.herokuapp.com/threads`

---

## Quick Reference: The 4 Steps

| Step | Action | Where |
|------|--------|-------|
| 1 | Create endpoint to receive webhooks | Your server |
| 2 | Subscribe app to webhook fields | App Dashboard |
| 3 | Enable account to receive notifications | API call to `/me/subscribed_apps` |
| 4 | Test by sending message to your IG account | Instagram app |

---

## Key Takeaways

1. **HTTPS Required** - Valid TLS/SSL certificate (no self-signed)
2. **Dual verification** - GET for subscription, POST for events
3. **Always validate signatures** - Use X-Hub-Signature-256 (SHA256)
4. **Respond 200 OK** - Always acknowledge receipt immediately
5. **Handle retries** - Implement deduplication logic
6. **App must be Live** - Webhooks only work for live apps
7. **Advanced Access** - Required for comments/live_comments
8. **No historical data** - Capture and store payloads you need
