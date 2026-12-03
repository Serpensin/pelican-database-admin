<?php

namespace Serpensin\DatabaseAdmin\Support;

use Illuminate\Cache\ArrayStore;
use Illuminate\Cache\NullStore;
use Illuminate\Contracts\Cache\LockProvider;
use Illuminate\Contracts\Cache\Repository;
use RuntimeException;

final class ConnectionFailureLimiter
{
    private const LIMIT = 30;
    private const WINDOW_SECONDS = 1800;

    private readonly string $key;

    public function __construct(private readonly Repository $cache, string $userId, string $databaseId)
    {
        $this->key = 'serpensin-database-admin:failures:'.hash('sha256', json_encode([$userId, $databaseId], JSON_THROW_ON_ERROR));
    }

    public function retryAfter(): int
    {
        $this->lockProvider();
        $state = $this->cache->get($this->key);

        return ($state['count'] ?? 0) >= self::LIMIT ? max(0, $state['expires'] - time()) : 0;
    }

    public function recordFailure(): void
    {
        $this->lockProvider()->lock($this->key.':lock', 30)->block(3, function (): void {
            $state = $this->cache->get($this->key);
            $now = time();
            if (($state['expires'] ?? 0) <= $now) {
                $state = ['count' => 0, 'expires' => $now + self::WINDOW_SECONDS];
            }
            $state['count'] = min(self::LIMIT, $state['count'] + 1);
            if (!$this->cache->put($this->key, $state, $state['expires'] - $now)) {
                throw new RuntimeException('Unable to persist the Adminer connection failure counter.');
            }
        });
    }

    private function lockProvider(): LockProvider
    {
        $store = $this->cache->getStore();
        if (!$store instanceof LockProvider || $store instanceof ArrayStore || $store instanceof NullStore) {
            throw new RuntimeException('Adminer requires a persistent cache store with atomic locks.');
        }

        return $store;
    }
}
