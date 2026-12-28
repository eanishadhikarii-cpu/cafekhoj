import http from 'k6/http';
import { check, sleep } from 'k6';

export const options = {
  stages: [
    { duration: '30s', target: 5 },
    { duration: '1m', target: 15 },
    { duration: '30s', target: 0 },
  ],
  thresholds: {
    http_req_failed: ['rate<0.02'],
    http_req_duration: ['p(95)<800'],
  },
};

const API_BASE = __ENV.API_BASE || 'http://127.0.0.1:8000/api/v1';

export default function () {
  const health = http.get(`${API_BASE}/health/`);
  check(health, { 'health 200': (r) => r.status === 200 });

  const cafes = http.get(`${API_BASE}/cafes/`);
  check(cafes, { 'cafes 200': (r) => r.status === 200 });

  const search = http.get(`${API_BASE}/cafes/?search=Birtamode`);
  check(search, { 'search 200': (r) => r.status === 200 });

  const plans = http.get(`${API_BASE}/subscription-plans/`);
  check(plans, { 'plans 200': (r) => r.status === 200 });

  sleep(1);
}
