# Deploying daryanameh.com (DirectAdmin)

The bundle is `public/`, zipped with its contents at the top level. It includes one hidden file, `.htaccess`.
Blocked until the domain is registered and points at the server.

## Prompt to paste

> Deploy the Daryanameh bundle to **daryanameh.com** only. Touch no other domain.
>
> 1. Confirm the domain exists in DirectAdmin and that its document root is `domains/daryanameh.com/public_html`. If it does not exist, stop and tell me.
> 2. If `public_html` holds anything other than DirectAdmin's placeholder page, download a dated backup first, and list what was there.
> 3. Issue the Let's Encrypt certificate for `daryanameh.com` and `www.daryanameh.com` **before** uploading, because the bundle's `.htaccess` sends everything to https.
> 4. Upload `daryanameh-deploy.zip` to `public_html` and extract it there. `index.html` must sit directly in `public_html`, not in a subfolder. Turn on "show hidden files" and confirm `.htaccess` is there. Delete the zip afterwards.
> 5. Check, and report each status code you actually saw:
>    - `https://daryanameh.com/` → 200, and `http://` and `www.` → 301 to it
>    - `/ports/kusadasi/`, `/news/feed.json`, `/manifest.webmanifest`, `/sw.js`, `/img/og/home.jpg` → 200
>    - `/deep/`, `/river-cruise/`, `/credits/`, `/journal/bandar-haye-naraazi/` → 200; `/offers/` → 404 (removed on purpose)
>    - `/no-such-page` → 404 showing «اینجا فقط آب است»
>    - `/news/feed.json` carries `Access-Control-Allow-Origin: *`
> 6. If any page gives a 500, rename `.htaccess` to `htaccess.off`, tell me, and stop.
