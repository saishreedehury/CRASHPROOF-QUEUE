# CRASHPROOF-QUEUE
## Queue design

I use the reliable queue pattern with Redis lists.
A worker uses BLMOVE to move a job from `jobs` to `processing`,
and removes it with LREM only after finishing.
So if a worker dies, the job is still in `processing`
and can be put back in the queue (recovery is the next step).

Why not Redis Streams: Streams track unfinished jobs automatically,
but lists are simpler and I can explain every step.
The trade-off is that I have to write the recovery logic myself.
