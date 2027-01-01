# Scripts

A script is JavaScript that runs before a request, or on its answer. In the window, open the **Script** part (`Alt K`, on a Mac `Cmd Option K`). In a request's file, each line starts with `# Before:` or `# After:`.

Below, only the script is shown.

## Keep a value for other requests

On the answer of `login`:

```js
env.token = response.json().access_token
```

From then on every request can say `Authorization: Bearer {{token}}`. In the window you can also right-click a value in the answer and choose "Take It from Every Answer".

## Sign in only when it's needed

Before the request:

```js
if (expired(env.token)) await run("login")
```

`expired` is true when there is no token, or when a JWT says that its time is over. `run` sends the saved request with its own scripts. It fails when the answer is 400 or more, and `try` can catch that:

```js
try {
  await run("login")
} catch (e) {
  console.log("No login:", e.message)
}
```

It also gives you the answer: `const list = (await run("orders/list")).json()`.

## Check the answer

```js
const order = response.json()

test("is created", () => response.status === 201)
test("has items", () => expect(order.items.length).toBeGreaterThan(0))
test("is fast", () => expect(response.time).to.be.below(300))
```

A check fails when its function returns `false` or throws. `curlew test` counts the checks and can write a JUnit report.

For a single check, `return` is enough. `true` is good, `false` counts as failed, in "Send all" and in `curlew test`:

```js
return response.json().status === "packed"
```

"Send all" and `curlew test` send up to 32 requests at the same time, and only when that can't change what comes back:

- `GET`, `HEAD` and `OPTIONS` go together. Everything else goes alone, in its place in the list.
- A request that reads a variable waits for the ones in the list that set it. When several set the same one, the last in the list wins.
- A request whose script runs another one, or sets a variable whose name isn't written in the script, goes alone. If a script sets one in a way that Curlew didn't see, the request fails and says so.
- When the server answers 429 or 503, or takes no more connections, the rest goes one by one, and the ones that only look are sent once more.

## Sign a request

```js
const time = String(Math.floor(Date.now() / 1000))
request.headers.set("X-Time", time)
request.headers.set("X-Sign", hmac(env.secret, time + request.body))
```

`hmac(key, text)` is HMAC-SHA256 in hex; `hmac(key, text, "base64")` gives base64.

## Change what is sent

```js
const body = JSON.parse(request.body)
body.id = uuid()
request.body = JSON.stringify(body)
```

`{{variables}}` in the body and the address are already filled in when a script reads them.

## Everything there is

| | |
|---|---|
| `env` | Variables, always as text. `env.a = 1` keeps one, `env["my-key"]` reads one with a dash. Lists and objects are kept as JSON |
| `request` | `method`, `url`, `body`, and `headers` with `get`, `set`, `has`, `delete` |
| `response` | `status`, `ok`, `time` in ms, `url`, `json()`, `text()`, and `headers` with `get` and `has`. Only after the answer |
| `await run("name")` | Sends a saved request and gives its `response` |
| `test("name", function)` | A check. The function can be `async` |
| `expect(value)` | `.toBe`, `.toEqual`, `.toContain`, `.toBeGreaterThan` and others, or `.to.equal`, `.to.eql`, `.to.include`, `.to.be.above`, `.to.have.property`, `.not` and others |
| `console.log(...)` | Shows something |
| `expired(token)`, `jwt(token)` | Whether a token is missing or over, and what it says about itself |
| `uuid()`, `random(1, 6)` | A new id, a whole number between two |
| `base64(text)`, `unbase64(text)` | For every text; `btoa` and `atob` are there, too |
| `sha256(text)`, `md5(text)`, `hmac(key, text)` | Checksums, in hex |

The language itself is modern JavaScript: `const`, arrow functions, `async`, `?.`, templates, regular expressions, `Date`, `JSON`, `Map` and so on. There is no `fetch`, no `require`, no `setTimeout` and no page.

## From Postman

These work as you know them:

- `pm.environment`, `pm.variables`, `pm.globals` and `pm.collectionVariables`, which are all the same variables here
- `pm.response` with `code`, `status`, `json()`, `text()`, `headers`, `responseTime`, `to.have.status(200)` and `to.be.ok`
- `pm.test`, `pm.expect` and `pm.request`
- `CryptoJS.SHA256`, `CryptoJS.MD5` and `CryptoJS.HmacSHA256`

`pm.sendRequest` isn't there: save that request and use `await run("its name")`. Scripts of a folder or a whole collection aren't imported; Curlew names them.

## Limits

A script can't read files, start programs or open connections. It's stopped after 5 seconds of work (waiting for a request doesn't count) and at 512 MB. It can run up to 200 requests, and requests that run each other up to 5 deep.
