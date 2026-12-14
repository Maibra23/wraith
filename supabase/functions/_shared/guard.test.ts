// Run with: node --test supabase/functions/_shared/guard.test.ts
import assert from 'node:assert/strict';
import { test } from 'node:test';

import {
  cleanSessionInfo,
  clientIp,
  MAX_SESSION_FIELD_CHARS,
  originAllowed,
  parseAllowedOrigins,
  WindowLimiter,
} from './guard.ts';

test('only listed origins may post from a browser', () => {
  const allowed = parseAllowedOrigins(' https://wraith.app/ ,https://www.wraith.app');
  assert.deepEqual(allowed, ['https://wraith.app', 'https://www.wraith.app']);
  assert.equal(originAllowed('https://wraith.app', allowed), true);
  assert.equal(originAllowed('https://wraith.app.attacker.com', allowed), false);
  assert.equal(originAllowed('https://evil.example', allowed), false);
});

test('no allowlist keeps the old open behaviour', () => {
  assert.equal(originAllowed('https://evil.example', parseAllowedOrigins(undefined)), true);
});

test('the limit holds per visitor and resets with the window', () => {
  const limiter = new WindowLimiter(3, 60_000);
  for (let i = 0; i < 3; i++) assert.equal(limiter.allow('a', 0), true);
  assert.equal(limiter.allow('a', 1), false);
  assert.equal(limiter.allow('b', 1), true, 'another visitor has its own count');
  assert.equal(limiter.allow('a', 60_000), true, 'a new window starts over');
});

test('the limiter does not grow without bound', () => {
  const limiter = new WindowLimiter(1, 60_000, 100);
  for (let i = 0; i < 1_000; i++) limiter.allow(`ip${i}`, 0);
  // @ts-ignore: reading the private map is the point of this test
  assert.ok(limiter.hits.size <= 100);
});

test('client ip prefers the edge network header', () => {
  const h = new Headers({ 'x-forwarded-for': '1.1.1.1, 2.2.2.2', 'cf-connecting-ip': '9.9.9.9' });
  assert.equal(clientIp(h), '9.9.9.9');
  assert.equal(clientIp(new Headers({ 'x-forwarded-for': '1.1.1.1, 2.2.2.2' })), '1.1.1.1');
  assert.equal(clientIp(new Headers()), 'unknown');
});

test('session info keeps only short strings', () => {
  const clean = cleanSessionInfo({ referrer: 'x'.repeat(10_000), os_family: 42, extra: 'dropped' });
  assert.equal(clean.referrer?.length, MAX_SESSION_FIELD_CHARS);
  assert.equal(clean.os_family, undefined);
  assert.equal('extra' in clean, false);
  assert.deepEqual(cleanSessionInfo('not an object').entry_path, undefined);
});
