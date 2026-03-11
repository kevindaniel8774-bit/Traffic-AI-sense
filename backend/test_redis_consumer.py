import redis
import time

def main():
    try:
        r = redis.Redis(host='localhost', port=6379, password='redis_secure_pass', decode_responses=True)
        # Test connection
        r.ping()
        print("Connected to Redis gracefully.")
        
        queue_name = "test_queue"
        
        # Producer
        print("Producing message...")
        r.lpush(queue_name, "Hello from Traffic AI System!")
        
        # Consumer
        print("Consuming message...")
        _, message = r.brpop(queue_name, timeout=5)
        print(f"Consumed message: {message}")
        
    except redis.ConnectionError as e:
        print(f"Failed to connect to Redis: {e}")

if __name__ == "__main__":
    main()
