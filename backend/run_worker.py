import os
from rq import SimpleWorker as Worker, Queue
from app.worker_queue import redis_conn

listen = ['video-processing']

if __name__ == '__main__':
    qs = [Queue(name, connection=redis_conn) for name in listen]
    worker = Worker(qs, connection=redis_conn)
    print("Starting RQ Worker for Video Processing...")
    worker.work()
