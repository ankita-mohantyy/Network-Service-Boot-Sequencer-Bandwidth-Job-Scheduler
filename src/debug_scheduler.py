"""Debug scheduler"""
from priority_scheduler import PreemptiveScheduler, JobState

jobs = [
    {"job_id": "JOB1", "description": "Job 1", "priority": 5, "burst_time": 10, "bandwidth_required": 100},
]

print("Creating scheduler...")
scheduler = PreemptiveScheduler(jobs, enable_aging=False)

print("Initial job state:")
for job in scheduler.jobs:
    print(f"  {job.job_id}: {job.state}, burst={job.burst_time}, executed={job.time_executed}")

# Manually run one iteration
print("\nManually checking first iteration...")
for job in scheduler.jobs:
    job.state = JobState.READY

ready_jobs = [j for j in scheduler.jobs if j.state == JobState.READY]
print(f"Ready jobs: {len(ready_jobs)}")

if ready_jobs:
    next_job = min(ready_jobs, key=lambda j: j.effective_priority())
    print(f"Selected: {next_job.job_id}")
    print(f"Remaining: {next_job.burst_time - next_job.time_executed}")
