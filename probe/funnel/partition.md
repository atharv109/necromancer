# Funnel partition

There is no laptop batch. The Vultr VM runs all remaining batches, beginning at
pool row offset **20395** (the 0-based line index in `pool.jsonl`). Its first new
row is `bluesnow`, immediately after batch 2's last checked index, 20394.

The VM also retries the 187 earlier rows still represented in
`has-tests-transient.jsonl`. No other machine runs those rows, so this creates no
overlap. Step 2 otherwise walks the pool in order and, with
`NECRO_POOL_OFFSET=20395`, refuses to select any earlier row unless its name is
in the transient retry set.
