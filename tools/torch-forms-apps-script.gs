/**
 * TORCH form inbox (Google Apps Script web app).
 * Every TORCH form (beta requests, NDA, survey, feedback, contact, submit, tips, claims)
 * posts here. Each one is added as a row in this Google Sheet and emailed to TO.
 * Supabase "submissions" still keeps a backup copy of everything.
 */
var TO = 'info@torchcharts.com';   // where form emails go (change any time, then Deploy > Manage deployments > Edit > New version)

function doPost(e) {
  var out = {success: false};
  try {
    var b = JSON.parse((e && e.postData && e.postData.contents) || '{}');
    var subject = String(b._subject || b.subject || 'TORCH form').slice(0, 150);
    if (!/torch/i.test(subject)) throw new Error('not a TORCH form');
    // --- Spam guards ---
    if (b._honey || b.website_url) return ok();                       // hidden bot-trap field was filled: drop quietly
    var text = JSON.stringify(b);
    if (text.length > 30000) throw new Error('too long');
    if ((text.match(/https?:\/\//g) || []).length > 6) return ok();   // link-stuffed spam
    if (/\b(viagra|casino|crypto ?invest|seo services|backlinks|loan offer)\b/i.test(text)) return ok();
    var cache = CacheService.getScriptCache();
    var who = String(b._replyto || b.email || b.Email || '').toLowerCase();
    var dupKey = 'd' + Utilities.base64Encode(Utilities.computeDigest(Utilities.DigestAlgorithm.MD5, subject + who + text.slice(0, 500)));
    if (cache.get(dupKey)) return ok();                               // same thing sent twice in 10 minutes
    cache.put(dupKey, '1', 600);
    if (who) { var n = Number(cache.get('w' + who) || 0); if (n >= 5) return ok(); cache.put('w' + who, String(n + 1), 3600); } // max 5 per email per hour
    var day = 'day' + Utilities.formatDate(new Date(), 'America/Chicago', 'yyyyMMdd');
    var sent = Number(cache.get(day) || 0); cache.put(day, String(sent + 1), 21600);
    var LIMIT = 90, emailIt = sent < LIMIT, last = sent === LIMIT - 1;  // the 90th email of the day carries a warning                                          // Gmail daily limit safety: after 90 emails/day, keep logging to the Sheet only
    var fields = {};
    Object.keys(b).forEach(function (k) {
      if (k.charAt(0) !== '_' && k !== 'subject' && k !== 'access_key') fields[k] = String(b[k] == null ? '' : b[k]).slice(0, 5000);
    });
    var reply = b._replyto || fields.email || fields.Email || '';

    // 1) Google Sheet: one tab per form type
    var ss = SpreadsheetApp.getActiveSpreadsheet();
    var tab = subject.replace(/:.*$/, '').replace(/[^\w &-]/g, '').slice(0, 60) || 'Forms';
    var sh = ss.getSheetByName(tab) || ss.insertSheet(tab);
    var head = sh.getLastRow() ? sh.getRange(1, 1, 1, sh.getLastColumn()).getValues()[0] : [];
    if (!head.length) { head = ['Received']; sh.appendRow(head); sh.setFrozenRows(1); }
    Object.keys(fields).forEach(function (k) { if (head.indexOf(k) < 0) { head.push(k); sh.getRange(1, head.length).setValue(k); } });
    sh.appendRow(head.map(function (h) { return h === 'Received' ? new Date() : (fields[h] || ''); }));

    // 2) Email
    var rows = Object.keys(fields).map(function (k) {
      return '<tr><td style="padding:6px 10px;background:#f3f4f6;font-weight:600;vertical-align:top">' + esc(k) +
             '</td><td style="padding:6px 10px">' + esc(fields[k]).replace(/\n/g, '<br>') + '</td></tr>';
    }).join('');
    var opts = {htmlBody: '<h2 style="font-family:sans-serif">' + esc(subject) + '</h2><table style="border-collapse:collapse;font-family:sans-serif;font-size:14px">' + rows +
                '</table><p style="font-family:sans-serif;color:#666">All submissions: ' + ss.getUrl() + '</p>', name: 'TORCH forms'};
    if (/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(reply)) opts.replyTo = reply;
    if (last) {
      subject = '[Daily email limit reached] ' + subject;
      opts.htmlBody = '<p style="font-family:sans-serif;background:#FFF4D6;border:1px solid #FFB800;padding:10px;border-radius:8px"><b>Heads up:</b> this is the 90th TORCH form email today, so emails pause until tomorrow. ' +
        'Nothing is lost: every new submission still goes into the Google Sheet (' + ss.getUrl() + ') and Supabase.</p>' + opts.htmlBody;
    }
    if (emailIt) MailApp.sendEmail(TO, subject, Object.keys(fields).map(function (k) { return k + ': ' + fields[k]; }).join('\n'), opts);
    out = {success: true};
  } catch (err) {
    out = {success: false, message: String(err)};
  }
  return ContentService.createTextOutput(JSON.stringify(out)).setMimeType(ContentService.MimeType.JSON);
}

function ok() { return ContentService.createTextOutput(JSON.stringify({success: true})).setMimeType(ContentService.MimeType.JSON); }

function doGet() { return ContentService.createTextOutput('TORCH form inbox is running.'); }

function esc(s) { return String(s).replace(/[&<>"]/g, function (c) { return {'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]; }); }

/** Run this once from the editor (select "testEmail", click Run) to grant permissions and get a test email. */
function testEmail() {
  doPost({postData: {contents: JSON.stringify({_subject: 'TORCH test form', name: 'Test', email: TO, message: 'If you got this, TORCH forms work.'})}});
}

/* ---------- Beta approval emails (Philip, Dec 21) ----------
 * On the "TORCH beta access request" tab, tick the "Approved" box on a person's row and they get an email
 * from your Gmail saying they're in, with how to log in. (Still add their email in Cloudflare Zero Trust >
 * Policies > "Torch beta testers" first, so the login works.)
 * One-time setup: pick setupApproval in the function menu at the top and press Run (allow the permissions).
 * That adds the Approved and "Approval email sent" columns and switches on the trigger.
 */
var REQ_TAB = 'TORCH beta access request';

function setupApproval() {
  var sh = SpreadsheetApp.getActiveSpreadsheet().getSheetByName(REQ_TAB);
  if (!sh) throw new Error('No "' + REQ_TAB + '" tab yet (it appears after the first request).');
  var head = sh.getRange(1, 1, 1, sh.getLastColumn()).getValues()[0];
  ['Approved', 'Approval email sent'].forEach(function (h) {
    if (head.indexOf(h) < 0) { head.push(h); sh.getRange(1, head.length).setValue(h); }
  });
  var col = head.indexOf('Approved') + 1, rows = Math.max(sh.getMaxRows() - 1, 1);
  sh.getRange(2, col, rows, 1).insertCheckboxes();
  ScriptApp.getProjectTriggers().forEach(function (t) { if (t.getHandlerFunction() === 'onApprove') ScriptApp.deleteTrigger(t); });
  ScriptApp.newTrigger('onApprove').forSpreadsheet(SpreadsheetApp.getActive()).onEdit().create();
}

function onApprove(e) {
  var sh = e.range.getSheet();
  if (sh.getName() !== REQ_TAB || e.range.getRow() < 2) return;
  var head = sh.getRange(1, 1, 1, sh.getLastColumn()).getValues()[0];
  if (e.range.getColumn() !== head.indexOf('Approved') + 1 || e.range.getValue() !== true) return;
  var row = sh.getRange(e.range.getRow(), 1, 1, head.length).getValues()[0];
  var sentCol = head.indexOf('Approval email sent') + 1;
  if (sentCol && row[sentCol - 1]) return;                         // already emailed once
  var col = function (n) { for (var i = 0; i < head.length; i++) if (String(head[i]).trim().toLowerCase() === n) return i; return -1; };  // "Email" or "email"
  var email = String(row[col('email')] || '').trim(), name = String(row[col('name')] || '').trim().split(/\s+/)[0] || 'there';
  if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(email)) return;
  var html = '<div style="font-family:sans-serif;font-size:15px;line-height:1.5;color:#0F172A">' +
    '<p>Hi ' + esc(name) + ',</p><p><b>You\'re in! 🔥</b> Your request to join the TORCH private beta was approved.</p>' +
    '<p><b>How to log in:</b><br>1. Go to <a href="https://torchcharts.com">torchcharts.com</a><br>' +
    '2. Enter this email address (' + esc(email) + ')<br>3. Type the one-time code we email you. That\'s it.</p>' +
    '<p>Please keep TORCH private until launch, as in the beta agreement, and use the Feedback button on any page to tell us what you think. Feedback is the deal.</p>' +
    '<p>Thank you for helping build TORCH.<br>Philip and the TORCH team</p></div>';
  MailApp.sendEmail(email, 'You\'re in: welcome to the TORCH beta', 'You\'re approved for the TORCH beta. Go to https://torchcharts.com, enter ' + email + ' and type the one-time code we email you.', {htmlBody: html, name: 'TORCH', replyTo: TO});
  if (sentCol) sh.getRange(e.range.getRow(), sentCol).setValue(new Date());
}
