"""
Preemptive Priority Scheduling Module
Simulates bandwidth-heavy jobs with priority scheduling and aging
"""

import heapq
from enum import Enum
from typing import List, Dict, Optional, Tuple
from dataclasses import dataclass, field
from datetime import datetime


class JobState(Enum):
    """Job execution states"""
    READY = "READY"
    RUNNING = "RUNNING"
    WAITING = "WAITING"
    COMPLETED = "COMPLETED"


@dataclass
class BandwidthJob:
    """Represents a bandwidth-heavy job"""
    job_id: str
    description: str
    priority: int
    burst_time: int
    bandwidth_required: int
    creation_time: int = 0
    age: int = 0
    wait_time: int = 0
    turnaround_time: int = 0
    state: JobState = JobState.READY
    time_executed: int = 0
    start_time: Optional[int] = None
    completion_time: Optional[int] = None

    def effective_priority(self) -> int:
        """Calculate effective priority with aging"""
        # Aging: priority decreases (gets better) over time
        aged_priority = max(1, self.priority - self.age)
        return aged_priority

    def __lt__(self, other):
        """Comparison for priority queue (lower priority value = higher priority)"""
        # First compare effective priority
        if self.effective_priority() != other.effective_priority():
            return self.effective_priority() < other.effective_priority()
        # Tie-break: FCFS (earlier creation time)
        return self.creation_time < other.creation_time


class ContextSwitch:
    """Records a context switch event"""
    def __init__(self, time: int, from_job: Optional[str], to_job: str, 
                 reason: str, from_priority: Optional[int] = None, 
                 to_priority: int = None):
        self.time = time
        self.from_job = from_job
        self.to_job = to_job
        self.reason = reason
        self.from_priority = from_priority
        self.to_priority = to_priority

    def __str__(self):
        from_str = f"{self.from_job}(P{self.from_priority})" if self.from_job else "IDLE"
        to_str = f"{self.to_job}(P{self.to_priority})"
        return f"[T{self.time:3d}] {from_str:30s} → {to_str:30s} | {self.reason}"


class PreemptiveScheduler:
    """Implements preemptive priority scheduling with optional aging"""

    def __init__(self, jobs: List[Dict], enable_aging: bool = False, 
                 aging_interval: int = 5):
        """
        Initialize scheduler
        
        Args:
            jobs: List of job dicts with job_id, priority, burst_time, etc.
            enable_aging: Enable priority aging to prevent starvation
            aging_interval: Increase age every N time units
        """
        self.original_jobs = jobs
        self.jobs = []
        self.enable_aging = enable_aging
        self.aging_interval = aging_interval
        self.context_switches = []
        self.current_time = 0
        self.current_job = None
        self.job_stats = {}

        # Create fresh job objects for this scheduler instance
        for idx, job_dict in enumerate(jobs):
            job = BandwidthJob(
                job_id=job_dict["job_id"],
                description=job_dict["description"],
                priority=job_dict["priority"],
                burst_time=job_dict["burst_time"],
                bandwidth_required=job_dict["bandwidth_required"],
                creation_time=idx  # Jobs created in order
            )
            self.jobs.append(job)
            self.job_stats[job.job_id] = {
                "wait_time": 0,
                "turnaround_time": 0,
                "preemptions": 0
            }

    def _get_next_job(self) -> Optional[BandwidthJob]:
        """Get highest priority job from ready queue"""
        ready_jobs = [j for j in self.jobs if j.state == JobState.READY]
        
        if not ready_jobs:
            return None
        
        # Find job with highest priority (lowest priority value)
        return min(ready_jobs, key=lambda j: j.effective_priority())

    def _age_jobs(self):
        """Increase age of all waiting jobs"""
        if not self.enable_aging:
            return
        
        for job in self.jobs:
            if job.state in (JobState.READY, JobState.WAITING):
                job.age += 1

    def schedule(self, time_quantum: int = 1) -> Dict:
        """
        Run preemptive priority scheduling simulation
        
        Args:
            time_quantum: Time slice for each job execution
            
        Returns:
            Dict with scheduling results, metrics, and context switches
        """
        self.context_switches = []
        self.current_time = 0
        self.current_job = None
        
        # Initialize all jobs as ready
        for job in self.jobs:
            job.state = JobState.READY

        completed_count = 0

        while completed_count < len(self.jobs):
            # Aging check every aging_interval
            if self.enable_aging and self.current_time > 0 and self.current_time % self.aging_interval == 0:
                self._age_jobs()

            # Get next job to execute
            ready_jobs = [j for j in self.jobs if j.state == JobState.READY]
            
            if not ready_jobs:
                # All jobs completed
                break

            # Find highest priority job
            next_job = min(ready_jobs, key=lambda j: j.effective_priority())

            # Check for preemption
            if self.current_job and self.current_job != next_job and self.current_job.state == JobState.RUNNING:
                # Preemption occurred
                self.current_job.state = JobState.READY
                self.job_stats[self.current_job.job_id]["preemptions"] += 1

                self.context_switches.append(ContextSwitch(
                    self.current_time,
                    self.current_job.job_id,
                    next_job.job_id,
                    "Preemption - higher priority",
                    self.current_job.effective_priority(),
                    next_job.effective_priority()
                ))

            # Start new job if not running
            if next_job.state != JobState.RUNNING:
                # Record wait time
                next_job.wait_time = self.current_time - next_job.creation_time
                next_job.start_time = self.current_time
                next_job.state = JobState.RUNNING

                if not self.current_job or self.current_job != next_job:
                    self.context_switches.append(ContextSwitch(
                        self.current_time,
                        self.current_job.job_id if self.current_job else None,
                        next_job.job_id,
                        "Start execution",
                        self.current_job.effective_priority() if self.current_job else None,
                        next_job.effective_priority()
                    ))

            self.current_job = next_job

            # Execute job for time quantum or until completion
            remaining = next_job.burst_time - next_job.time_executed
            exec_time = min(time_quantum, remaining)
            next_job.time_executed += exec_time
            self.current_time += exec_time

            # Check if job completed
            if next_job.time_executed >= next_job.burst_time:
                next_job.state = JobState.COMPLETED
                next_job.completion_time = self.current_time
                next_job.turnaround_time = next_job.completion_time - next_job.creation_time
                completed_count += 1

                self.context_switches.append(ContextSwitch(
                    self.current_time,
                    next_job.job_id,
                    None,
                    "Completed",
                    next_job.effective_priority(),
                    None
                ))

                self.current_job = None
                self.job_stats[next_job.job_id]["wait_time"] = next_job.wait_time
                self.job_stats[next_job.job_id]["turnaround_time"] = next_job.turnaround_time

        return self._generate_report()

    def _generate_report(self) -> Dict:
        """Generate comprehensive scheduling report"""
        completed_jobs = [j for j in self.jobs if j.state == JobState.COMPLETED]
        
        # Calculate metrics
        total_wait_time = sum(j.wait_time for j in completed_jobs)
        avg_wait_time = total_wait_time / len(completed_jobs) if completed_jobs else 0
        
        total_turnaround = sum(j.turnaround_time for j in completed_jobs)
        avg_turnaround = total_turnaround / len(completed_jobs) if completed_jobs else 0
        
        total_preemptions = sum(self.job_stats[j.job_id]["preemptions"] 
                               for j in self.jobs)

        # Sort jobs by completion time for report
        completed_jobs.sort(key=lambda j: j.completion_time if j.completion_time else float('inf'))

        return {
            "success": True,
            "total_time": self.current_time,
            "scheduling_type": "Preemptive Priority with Aging" if self.enable_aging else "Preemptive Priority",
            "metrics": {
                "average_wait_time": round(avg_wait_time, 2),
                "average_turnaround_time": round(avg_turnaround, 2),
                "total_preemptions": total_preemptions,
                "cpu_utilization": f"{(sum(j.burst_time for j in self.jobs) / self.current_time * 100):.1f}%" if self.current_time > 0 else "0%"
            },
            "job_details": [
                {
                    "job_id": j.job_id,
                    "description": j.description,
                    "priority": j.priority,
                    "original_priority": j.priority,
                    "final_age": j.age,
                    "effective_priority": j.effective_priority(),
                    "priority_improved": j.priority - j.effective_priority(),
                    "burst_time": j.burst_time,
                    "start_time": j.start_time,
                    "completion_time": j.completion_time,
                    "wait_time": j.wait_time,
                    "turnaround_time": j.turnaround_time,
                    "preemptions": self.job_stats[j.job_id]["preemptions"],
                    "bandwidth_required": j.bandwidth_required
                }
                for j in completed_jobs
            ],
            "context_switches": [
                {
                    "time": cs.time,
                    "from_job": cs.from_job,
                    "to_job": cs.to_job,
                    "reason": cs.reason,
                    "from_priority": cs.from_priority,
                    "to_priority": cs.to_priority
                }
                for cs in self.context_switches
            ]
        }

    def print_context_switch_log(self):
        """Print formatted context switch log"""
        print("\n" + "="*100)
        print("CONTEXT SWITCH LOG")
        print("="*100)
        for cs in self.context_switches:
            print(cs)
        print("="*100)

    def compare_with_aging(self, jobs_data: List[Dict]) -> Dict:
        """
        Compare scheduling with and without aging
        
        Returns:
            Dict comparing metrics for low-priority jobs
        """
        scheduler_no_aging = PreemptiveScheduler(jobs_data, enable_aging=False)
        scheduler_with_aging = PreemptiveScheduler(jobs_data, enable_aging=True)

        result_no_aging = scheduler_no_aging.schedule()
        result_with_aging = scheduler_with_aging.schedule()

        # Find low-priority jobs (priority <= 3)
        low_priority_jobs = [j for j in jobs_data if j["priority"] <= 3]

        comparison = {
            "scenario": "Starvation & Aging Comparison",
            "low_priority_jobs": [j["job_id"] for j in low_priority_jobs],
            "without_aging": result_no_aging,
            "with_aging": result_with_aging,
            "analysis": {}
        }

        # Analyze impact on low-priority jobs
        for low_job_id in [j["job_id"] for j in low_priority_jobs]:
            no_aging_job = next((j for j in result_no_aging["job_details"] 
                               if j["job_id"] == low_job_id), None)
            with_aging_job = next((j for j in result_with_aging["job_details"] 
                                  if j["job_id"] == low_job_id), None)

            if no_aging_job and with_aging_job:
                comparison["analysis"][low_job_id] = {
                    "wait_time_improvement": (
                        no_aging_job["wait_time"] - with_aging_job["wait_time"]
                    ),
                    "wait_time_without_aging": no_aging_job["wait_time"],
                    "wait_time_with_aging": with_aging_job["wait_time"],
                    "preemptions_without_aging": no_aging_job["preemptions"],
                    "preemptions_with_aging": with_aging_job["preemptions"]
                }

        return comparison
