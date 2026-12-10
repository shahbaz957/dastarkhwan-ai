#!/usr/bin/env bash
# Smoke-test every contract endpoint. Usage: ./test_contracts.sh [base_url]
set -u
B="${1:-http://localhost:8000}"
echo "== GET /health";            curl -s "$B/health"; echo
echo "== GET /menu (count)";      curl -s "$B/menu" | python3 -c "import sys,json;d=json.load(sys.stdin);assert any(i.get('type')=='deal' and i.get('slots') for i in d['items']);assert all(i.get('aliases') and i.get('tags') is not None and i.get('prep_time_minutes') for i in d['items']);print(len(d['items']),'items, deal+aliases+tags+prep_time OK')"
echo "== POST /chat order";       curl -s -X POST "$B/chat" -H 'Content-Type: application/json' -d '{"session_id":"s1","message":"ek chicken karahi half aur 2 naan","channel":"voice"}'; echo
echo "== POST /chat clarify";     curl -s -X POST "$B/chat" -H 'Content-Type: application/json' -d '{"session_id":"s1","message":"karahi chahiye","channel":"text"}' | python3 -c "import sys,json;d=json.load(sys.stdin);print(d['reply_text'],'| needs_confirmation:',d['needs_confirmation'])"
echo "== POST /orders/confirm";   curl -s -X POST "$B/orders/confirm" -H 'Content-Type: application/json' -d '{"session_id":"s1"}'; echo
echo "== GET /orders/ord_1001";   curl -s "$B/orders/ord_1001"; echo
echo "== GET /admin/queue";       curl -s "$B/admin/queue" | python3 -c "import sys,json;d=json.load(sys.stdin);print(len(d['orders']),'order(s) in queue')"
echo "== PATCH /admin/orders/ord_1001"; curl -s -X PATCH "$B/admin/orders/ord_1001" -H 'Content-Type: application/json' -d '{"status":"preparing","eta_minutes":20}'; echo
echo "== PATCH /admin/menu/seekh_kebab"; curl -s -X PATCH "$B/admin/menu/seekh_kebab" -H 'Content-Type: application/json' -d '{"available":true}' | python3 -c "import sys,json;d=json.load(sys.stdin);print(d['id'],'available:',d['available'])"
echo "== POST /reservations";     curl -s -X POST "$B/reservations" -H 'Content-Type: application/json' -d '{"name":"Demo Guest","phone":"0300-0000000","date":"2026-12-12","time":"20:00","party_size":4}'; echo
echo "== GET /admin/reservations"; curl -s "$B/admin/reservations"; echo
echo "== POST /chat deal";        curl -s -X POST "$B/chat" -H 'Content-Type: application/json' -d '{"session_id":"s1","message":"Deal 2 with Pepsi instead of 7up, kam mirch","channel":"text"}' | python3 -c "import sys,json;d=json.load(sys.stdin);i=d['cart']['items'][0];assert i['selections']['drink']=='pepsi_345ml' and d['cart']['total']==1049 and d['evaluation']['passed'];print('deal selections+total+evaluation OK')"
echo "== POST /orders/ord_1001/cancel"; curl -s -X POST "$B/orders/ord_1001/cancel" -H 'Content-Type: application/json' -d '{}'; echo
echo "== POST /feedback";         curl -s -X POST "$B/feedback" -H 'Content-Type: application/json' -d '{"order_id":"ord_1001","rating":5,"tags":[]}'; echo
echo "== GET /admin/analytics";   curl -s "$B/admin/analytics" | python3 -c "import sys,json;d=json.load(sys.stdin);assert d['top_dishes'] and d['deal_performance'];print('analytics OK')"
python3 -c "import json;sc=json.load(open('eval/scenarios.json'));seed=json.load(open('data/seed_menu.json'));ids={i['id'] for i in seed['items']};assert all(c['item_id'] in ids for s in sc for c in s['expected_cart']);print(len(sc),'scenarios, all cart ids exist in seed')"
echo "== GET /admin/inventory"; curl -s "$B/admin/inventory" | python3 -c "import sys,json;d=json.load(sys.stdin);assert d['ingredients'];print(len(d['ingredients']),'ingredients OK')"
echo "== GET /admin/inventory/alerts"; curl -s "$B/admin/inventory/alerts"; echo
echo "== GET /admin/advance-pickups"; curl -s "$B/admin/advance-pickups" | python3 -c "import sys,json;d=json.load(sys.stdin);assert d['advance_pickups'][0]['pickup_code'];print('advance pickup OK')"
echo "== POST /admin/analytics/query"; curl -s -X POST "$B/admin/analytics/query" -H 'Content-Type: application/json' -d '{"question":"Which dish sold most this week?"}'; echo
echo "== POST /admin/purchase-orders"; curl -s -X POST "$B/admin/purchase-orders" -H 'Content-Type: application/json' -d '{}'; echo
echo "== PATCH /admin/purchase-orders/po_501"; curl -s -X PATCH "$B/admin/purchase-orders/po_501" -H 'Content-Type: application/json' -d '{"status":"approved"}'; echo
echo "== PATCH /admin/handoffs/ho_301"; curl -s -X PATCH "$B/admin/handoffs/ho_301" -H 'Content-Type: application/json' -d '{"action":"approve"}'; echo
echo "== GET /admin/failures + daily-summary"; curl -s "$B/admin/failures"; echo; curl -s "$B/admin/daily-summary"; echo
python3 -c "import json;seed=json.load(open('data/seed_menu.json'));assert seed['ingredients'] and seed['operating_hours'] and all('recipe' in i for i in seed['items']);print('seed inventory+recipes+hours OK')"
