<?php

namespace Illuminate\Contracts\Cache {
    interface LockProvider {}
    interface Repository {}
}

namespace Serpensin\DatabaseAdmin\Support {
    function time(): int { return $GLOBALS['fixtureNow']; }
}

namespace {
    use Illuminate\Contracts\Cache\LockProvider;
    use Illuminate\Contracts\Cache\Repository;
    use Serpensin\DatabaseAdmin\Support\ConnectionFailureLimiter;

    require __DIR__.'/../src/Support/ConnectionFailureLimiter.php';

    function check(bool $ok): void {
        if (!$ok) {
            throw new \RuntimeException('Assertion failed at line '.debug_backtrace(DEBUG_BACKTRACE_IGNORE_ARGS, 1)[0]['line']);
        }
    }

    $cache = new class implements Repository, LockProvider {
        private array $values = [];
        private bool $locked = false;
        public bool $failWrite = false;

        public function getStore() { return $this; }
        public function get(string $key) {
            return ($this->values[$key][1] ?? 0) > timeForFixture() ? $this->values[$key][0] : null;
        }
        public function put(string $key, array $value, int $ttl): bool {
            check($this->locked);
            if ($this->failWrite) { return false; }
            $this->values[$key] = [$value, timeForFixture() + $ttl];
            return true;
        }
        public function lock(string $key, int $seconds) {
            return new class(function (callable $callback) {
                check(!$this->locked);
                $this->locked = true;
                try { return $callback(); } finally { $this->locked = false; }
            }) {
                public function __construct(private \Closure $run) {}
                public function block(int $wait, callable $callback) { return ($this->run)($callback); }
            };
        }
    };
    function timeForFixture(): int { return $GLOBALS['fixtureNow']; }
    $GLOBALS['fixtureNow'] = 1_000;

    $first = new ConnectionFailureLimiter($cache, 'user-1', 'db-1');
    $freshSession = new ConnectionFailureLimiter($cache, 'user-1', 'db-1');
    for ($i = 0; $i < 29; $i++) { $first->recordFailure(); }
    check($freshSession->retryAfter() === 0);
    $GLOBALS['fixtureNow']++;
    $freshSession->recordFailure();
    check($first->retryAfter() === 1799);
    check((new ConnectionFailureLimiter($cache, 'user-2', 'db-1'))->retryAfter() === 0);
    check((new ConnectionFailureLimiter($cache, 'user-1', 'db-2'))->retryAfter() === 0);
    $GLOBALS['fixtureNow'] = 2799;
    $first->recordFailure();
    check($freshSession->retryAfter() === 1);
    $GLOBALS['fixtureNow'] = 2800;
    check($freshSession->retryAfter() === 0);
    $freshSession->recordFailure();
    check($freshSession->retryAfter() === 0);
    $cache->failWrite = true;
    try {
        $first->recordFailure();
        throw new \LogicException('An unavailable cache must not silently drop a failure.');
    } catch (\RuntimeException $error) {
        check($error->getMessage() === 'Unable to persist the Adminer connection failure counter.');
    }
    echo "Connection failure policy: OK\n";
}
