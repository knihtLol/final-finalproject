#!/usr/bin/env python3
"""
Quick test script to verify admin login and get a valid token
"""

import requests
import json

BASE_URL = 'http://localhost:5000/api'

# Login as admin
print("🔐 Logging in as admin...")
response = requests.post(f'{BASE_URL}/auth/login', json={
    'email': 'a.admin@aui.ma',
    'password': 'administrator'
})

if response.status_code == 200:
    data = response.json()
    token = data['access_token']
    user = data['user']

    print(f"✅ Login successful!")
    print(f"   User: {user['email']}")
    print(f"   Is Admin: {user['is_admin']}")
    print(f"\n📋 Token: {token}\n")

    # Test admin endpoints
    headers = {'Authorization': f'Bearer {token}'}

    print("📊 Testing admin stats endpoint...")
    stats_response = requests.get(f'{BASE_URL}/admin/stats', headers=headers)
    print(f"   Status: {stats_response.status_code}")
    if stats_response.status_code == 200:
        print(f"   ✅ Stats: {stats_response.json()}")
    else:
        print(f"   ❌ Error: {stats_response.text}")

    print("\n📚 Testing admin bookings endpoint...")
    bookings_response = requests.get(f'{BASE_URL}/admin/bookings', headers=headers)
    print(f"   Status: {bookings_response.status_code}")
    if bookings_response.status_code == 200:
        print(f"   ✅ Bookings: {bookings_response.json()}")
    else:
        print(f"   ❌ Error: {bookings_response.text}")

else:
    print(f"❌ Login failed: {response.status_code}")
    print(f"   Error: {response.text}")
