"""
Time-of-Day Scheduling Module (Bonus Feature)
Adjusts job priorities based on time of day (peak vs off-peak hours)
"""

from enum import Enum
from typing import List, Dict
from datetime import datetime, time


class TimeOfDay(Enum):
    """Time periods for scheduling policies"""
    NIGHT = "NIGHT"        # 8 PM - 6 AM: Background jobs prioritized
    MORNING = "MORNING"    # 6 AM - 9 AM: User operations prioritized
    PEAK = "PEAK"          # 9 AM - 5 PM: Mixed, high-priority critical jobs
    EVENING = "EVENING"    # 5 PM - 8 PM: Gradual transition to night


class TimeOfDayScheduler:
    """Manages dynamic job priority adjustment based on time of day"""

    # Time of day windows (hour ranges)
    SCHEDULE = {
        TimeOfDay.NIGHT: (20, 6),      # 8 PM to 6 AM
        TimeOfDay.MORNING: (6, 9),      # 6 AM to 9 AM
        TimeOfDay.PEAK: (9, 17),        # 9 AM to 5 PM
        TimeOfDay.EVENING: (17, 20)     # 5 PM to 8 PM
    }

    # Priority adjustments by time of day and job type
    PRIORITY_ADJUSTMENTS = {
        TimeOfDay.NIGHT: {
            "BACKUP_FULL": 10,           # Backups encouraged at night
            "OS_UPDATE": 9,
            "LOG_UPLOAD": 8,
            "SYNC_DATA": 7,
            "ANALYTICS": 6,
            "VIDEO_STREAM": 2,           # Entertainment deprioritized
            "PATCH_DEPLOY": 4
        },
        TimeOfDay.MORNING: {
            "OS_UPDATE": 9,              # Critical patches in morning
            "PATCH_DEPLOY": 8,
            "DATABASE_SERVICE": 7,
            "API_GATEWAY": 6,
            "VIDEO_STREAM": 5,           # Users active, streaming OK
            "BACKUP_FULL": 2,            # Backups suspended
            "LOG_UPLOAD": 3
        },
        TimeOfDay.PEAK: {
            "PATCH_DEPLOY": 10,          # Emergency patches
            "VIDEO_STREAM": 8,           # High demand
            "SYNC_DATA": 7,
            "API_GATEWAY": 6,
            "OS_UPDATE": 4,              # Batched for night
            "BACKUP_FULL": 1,            # Minimal impact
            "LOG_UPLOAD": 3,
            "ANALYTICS": 2
        },
        TimeOfDay.EVENING: {
            "BACKUP_FULL": 8,            # Transition to evening
            "LOG_UPLOAD": 7,
            "OS_UPDATE": 6,
            "VIDEO_STREAM": 5,
            "SYNC_DATA": 4,
            "ANALYTICS": 3,
            "PATCH_DEPLOY": 2
        }
    }

    @staticmethod
    def get_time_period(hour: int) -> TimeOfDay:
        """
        Determine time period from hour (0-23)
        
        Args:
            hour: Hour of day (0-23)
            
        Returns:
            TimeOfDay enum value
        """
        if 20 <= hour or hour < 6:
            return TimeOfDay.NIGHT
        elif 6 <= hour < 9:
            return TimeOfDay.MORNING
        elif 9 <= hour < 17:
            return TimeOfDay.PEAK
        else:  # 17 <= hour < 20
            return TimeOfDay.EVENING

    @staticmethod
    def get_adjusted_priority(job_id: str, hour: int) -> int:
        """
        Get priority adjusted for current time of day
        
        Args:
            job_id: ID of the job
            hour: Current hour (0-23)
            
        Returns:
            Adjusted priority (1-10)
        """
        period = TimeOfDayScheduler.get_time_period(hour)
        adjustments = TimeOfDayScheduler.PRIORITY_ADJUSTMENTS[period]
        
        # Return adjusted priority if found, else default
        return adjustments.get(job_id, 5)

    @staticmethod
    def apply_time_based_scheduling(jobs: List[Dict], hour: int) -> List[Dict]:
        """
        Apply time-of-day adjustments to job list
        
        Args:
            jobs: Original job list
            hour: Current hour (0-23)
            
        Returns:
            Adjusted job list with new priorities
        """
        period = TimeOfDayScheduler.get_time_period(hour)
        adjusted_jobs = []

        for job in jobs:
            adjusted_job = job.copy()
            adjusted_job["original_priority"] = job["priority"]
            adjusted_job["time_period"] = period.value
            adjusted_job["priority"] = TimeOfDayScheduler.get_adjusted_priority(
                job["job_id"], hour
            )
            adjusted_jobs.append(adjusted_job)

        return adjusted_jobs

    @staticmethod
    def generate_daily_schedule(jobs: List[Dict]) -> Dict:
        """
        Generate scheduling report for a full 24-hour day
        
        Args:
            jobs: Bandwidth jobs configuration
            
        Returns:
            Dict with hourly scheduling recommendations
        """
        from priority_scheduler import PreemptiveScheduler

        schedule = {
            "date": datetime.now().strftime("%Y-%m-%d"),
            "total_jobs": len(jobs),
            "hourly_schedule": {}
        }

        for hour in range(24):
            period = TimeOfDayScheduler.get_time_period(hour)
            adjusted_jobs = TimeOfDayScheduler.apply_time_based_scheduling(jobs, hour)
            
            # Sort by adjusted priority
            sorted_jobs = sorted(adjusted_jobs, 
                               key=lambda x: (x["priority"], x["job_id"]))

            schedule["hourly_schedule"][hour] = {
                "time": f"{hour:02d}:00 - {(hour+1)%24:02d}:00",
                "period": period.value,
                "job_execution_order": [
                    {
                        "job_id": j["job_id"],
                        "description": j["description"],
                        "original_priority": j.get("original_priority", j["priority"]),
                        "adjusted_priority": j["priority"],
                        "adjustment_reason": TimeOfDayScheduler._get_adjustment_reason(
                            j["job_id"], period
                        )
                    }
                    for j in sorted_jobs
                ]
            }

        return schedule

    @staticmethod
    def _get_adjustment_reason(job_id: str, period: TimeOfDay) -> str:
        """Get reason for priority adjustment"""
        reasons = {
            TimeOfDay.NIGHT: {
                "BACKUP_FULL": "Backup optimal during low activity",
                "OS_UPDATE": "Update ideal when no users online",
                "ANALYTICS": "Background collection at night",
                "VIDEO_STREAM": "Entertainment deprioritized"
            },
            TimeOfDay.MORNING: {
                "OS_UPDATE": "Patches available before peak",
                "PATCH_DEPLOY": "Critical patches for users",
                "DATABASE_SERVICE": "Prepare for daily peak",
                "BACKUP_FULL": "Suspended to avoid conflicts"
            },
            TimeOfDay.PEAK: {
                "PATCH_DEPLOY": "Emergency only",
                "VIDEO_STREAM": "High user demand",
                "API_GATEWAY": "User-facing service",
                "BACKUP_FULL": "Minimal impact priority"
            },
            TimeOfDay.EVENING: {
                "BACKUP_FULL": "Transition to evening window",
                "OS_UPDATE": "Preparing for night batch",
                "VIDEO_STREAM": "Gradual transition"
            }
        }

        period_reasons = reasons.get(period, {})
        return period_reasons.get(job_id, "Standard scheduling")

    @staticmethod
    def print_daily_schedule(schedule: Dict):
        """Pretty print daily schedule"""
        print("\n" + "="*120)
        print(f"24-HOUR TIME-OF-DAY SCHEDULING POLICY - {schedule['date']}")
        print("="*120)

        for hour, hour_data in schedule["hourly_schedule"].items():
            print(f"\n⏰ {hour_data['time']} [{hour_data['period']}]")
            print("-" * 120)
            
            for i, job in enumerate(hour_data["job_execution_order"], 1):
                orig = job["original_priority"]
                adj = job["adjusted_priority"]
                arrow = "↑" if adj < orig else ("↓" if adj > orig else "→")
                
                print(f"  {i}. {job['job_id']:20s} | P{orig}→{adj} {arrow} | {job['adjustment_reason']}")
                print(f"     └─ {job['description']}")

        print("\n" + "="*120)
        print("Legend: ↑ = Priority increased  |  ↓ = Priority decreased  |  → = No change")
        print("="*120)
