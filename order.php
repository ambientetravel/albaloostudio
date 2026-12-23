<?php
/* alBaloo Studio: order form handler. No third party.
   1. validate  2. save outside the web root, so a mail fault never loses a request  3. email the studio
   Answers JSON to script.js, or redirects when JavaScript is off. */
declare(strict_types=1);
ini_set('display_errors', '0');
header('Cache-Control: no-store');
header('X-Robots-Tag: noindex');

const TO = 'hello@albaloostudio.com';
$wantsJson = strpos($_SERVER['HTTP_ACCEPT'] ?? '', 'application/json') !== false;

function done(int $code, bool $ok, string $msg, bool $json): void {
    http_response_code($json ? $code : 303);
    if ($json) {
        header('Content-Type: application/json; charset=utf-8');
        echo json_encode(['ok' => $ok, 'message' => $msg]);
    } else {
        header('Location: /?' . ($ok ? 'sent=1' : 'sent=0') . '#order');
    }
    exit;
}
function field(string $k, int $max, bool $multi = false): string {
    $v = $_POST[$k] ?? '';
    if (!is_string($v)) return '';
    $v = preg_replace($multi ? '/[\x00-\x08\x0B-\x1F\x7F]/' : '/[\x00-\x1F\x7F]+/', $multi ? '' : ' ', str_replace("\r\n", "\n", $v));
    if ($v === null) return '';
    $v = trim($v);
    return preg_match('/^.{0,' . $max . '}/us', $v, $m) ? $m[0] : '';
}

if (($_SERVER['REQUEST_METHOD'] ?? '') !== 'POST') { header('Location: /#order', true, 303); exit; }
if (field('website', 200) !== '') done(200, true, 'Thank you.', $wantsJson);   // honeypot: say yes, do nothing

$f = [
    'Needs'     => field('what_they_need', 400),
    'Brief'     => field('brief', 6000, true),
    'Budget'    => field('budget', 60),
    'Timing'    => field('timing', 60),
    'Reply by'  => field('reply_by', 20),
    'Phone'     => field('phone', 60),
    'Call time' => field('call_time', 120),
    'Time zone' => field('timezone', 80),
    'Name'      => field('name', 120),
    'Email'     => field('email', 200),
    'Company'   => field('company', 160),
];
if ($f['Brief'] === '' || $f['Name'] === '' || !filter_var($f['Email'], FILTER_VALIDATE_EMAIL))
    done(422, false, 'Please add your name, a valid email and a few lines about the project.', $wantsJson);
if ($f['Reply by'] === 'Call me' && $f['Phone'] === '')
    done(422, false, 'Please add a phone number so we can call you.', $wantsJson);

/* the store sits beside the web root, never inside it */
$store = dirname(__DIR__, 2) . '/albaloo-orders';
if (!is_dir($store)) @mkdir($store, 0700, true);

/* at most 6 requests an hour from one address (stored as a hash) */
$ip = hash('sha256', 'albaloo|' . ($_SERVER['REMOTE_ADDR'] ?? ''));
$rate = $store . '/rate.json';
$fh = @fopen($rate, 'c+');
if ($fh && flock($fh, LOCK_EX)) {
    $now = time();
    $seen = json_decode((string) stream_get_contents($fh), true) ?: [];
    foreach ($seen as $k => $ts) { $seen[$k] = array_values(array_filter($ts, fn($t) => $t > $now - 3600)); if (!$seen[$k]) unset($seen[$k]); }
    $blocked = count($seen[$ip] ?? []) >= 6;
    if (!$blocked) $seen[$ip][] = $now;
    ftruncate($fh, 0); rewind($fh); fwrite($fh, json_encode($seen)); flock($fh, LOCK_UN);
    if ($blocked) done(429, false, 'Too many requests from this connection. Please write to ' . TO . '.', $wantsJson);
}
if ($fh) fclose($fh);

$ref = 'AB-' . gmdate('ymd') . '-' . strtoupper(bin2hex(random_bytes(2)));
$row = json_encode(['ref' => $ref, 'at' => gmdate('c')] + $f, JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES) . "\n";
$saved = @file_put_contents($store . '/orders-' . gmdate('Y') . '.jsonl', $row, FILE_APPEND | LOCK_EX) !== false;
if ($saved) @chmod($store . '/orders-' . gmdate('Y') . '.jsonl', 0600);

$body = "Reference: $ref\n\n";
foreach ($f as $k => $v) if ($v !== '' && $k !== 'Brief') $body .= str_pad($k . ':', 12) . $v . "\n";
$body .= "\n--- Brief ---\n" . $f['Brief'] . "\n\nReply to this email to answer them directly.\n";
$subject = 'New project request ' . $ref . ': ' . ($f['Needs'] ?: 'no category');
$headers = implode("\r\n", [
    'From: alBaloo Studio website <' . TO . '>',
    'Reply-To: ' . $f['Email'],
    'MIME-Version: 1.0', 'Content-Type: text/plain; charset=UTF-8', 'Content-Transfer-Encoding: base64',
]);
$mailed = @mail(TO, '=?UTF-8?B?' . base64_encode($subject) . '?=', chunk_split(base64_encode($body)), $headers, '-f' . TO);

if (!$saved && !$mailed) done(500, false, 'Something went wrong on our side. Please write to ' . TO . '.', $wantsJson);
done(200, true, $ref, $wantsJson);
