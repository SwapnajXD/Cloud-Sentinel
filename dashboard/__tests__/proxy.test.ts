/** @jest-environment node */
import { GET, POST } from '@/app/api/[...path]/route';

afterEach(() => jest.restoreAllMocks());

it('awaits asynchronous route params and forwards authenticated report requests', async () => {
  const fetchMock = jest.spyOn(global, 'fetch').mockResolvedValue(new Response('{"id":17}', { status: 200 }));
  const response = await GET(new Request('http://localhost/api/reports/17?limit=1', {
    headers: { Authorization: 'Bearer test-token', 'X-Forwarded-For': '198.51.100.10' },
  }), { params: Promise.resolve({ path: ['reports', '17'] }) });
  const [target, options] = fetchMock.mock.calls[0];
  expect((target as URL).pathname).toBe('/api/reports/17');
  expect((target as URL).search).toBe('?limit=1');
  expect((options?.headers as Headers).get('authorization')).toBe('Bearer test-token');
  expect((options?.headers as Headers).get('x-forwarded-for')).toBeNull();
  expect(await response.json()).toEqual({ id: 17 });
});

it('preserves POST request bodies through the upgraded proxy', async () => {
  const fetchMock = jest.spyOn(global, 'fetch').mockResolvedValue(new Response('{"status":"queued"}', { status: 202 }));
  const body = JSON.stringify({ region: 'us-east-1' });
  const response = await POST(new Request('http://localhost/api/audit', { method: 'POST', body }),
    { params: Promise.resolve({ path: ['audit'] }) });
  expect(fetchMock.mock.calls[0][1]?.body).toBe(body);
  expect(response.status).toBe(202);
});
