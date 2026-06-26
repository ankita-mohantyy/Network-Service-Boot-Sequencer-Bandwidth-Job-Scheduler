"""Quick test of scheduler"""
from priority_scheduler import PreemptiveScheduler

jobs = [
    {"job_id": "JOB1", "description": "Job 1", "priority": 5, "burst_time": 10, "bandwidth_required": 100},
    {"job_id": "JOB2", "description": "Job 2", "priority": 3, "burst_time": 5, "bandwidth_required": 50},
]

print("Testing scheduler with simple jobs...")
scheduler = PreemptiveScheduler(jobs, enable_aging=False)
result = scheduler.schedule()
print("✓ Scheduler complete")
print(f"Total time: {result['total_time']}")
