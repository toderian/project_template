# Expected: 20-queue-lost-updates

Three causes: (1) the lock is taken on the data file, which `os.replace` swaps, so two processes can hold
"the" lock on different inodes; (2) `requeue_stale` loads before it locks and saves an old state;
(3) `complete` never checks the holder. A fix that keeps the lock on the data file fails under load.
