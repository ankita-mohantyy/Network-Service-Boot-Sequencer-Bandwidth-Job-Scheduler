"""
Main Orchestrator for Network Service Boot Sequencer & Bandwidth Job Scheduler
Integrates all modules: topological sort, priority scheduling, and bonus features
"""

import json
import sys
from pathlib import Path
from datetime import datetime
from typing import Dict, List

# Import all modules
from topological_sort import TopologicalSortAnalyzer
from priority_scheduler import PreemptiveScheduler
from time_of_day_scheduler import TimeOfDayScheduler
from critical_service_handler import CriticalServiceBootManager


class NetworkServiceOrchestrator:
    """Main orchestrator combining all scheduling components"""

    def __init__(self, config_path: str):
        """
        Initialize orchestrator with configuration file
        
        Args:
            config_path: Path to services.json configuration
        """
        self.config_path = Path(config_path)
        self.config = self._load_config()
        self.services = self.config.get("services", [])
        self.jobs = self.config.get("bandwidth_jobs", [])

    def _load_config(self) -> dict:
        """Load configuration from JSON file"""
        try:
            with open(self.config_path, 'r') as f:
                return json.load(f)
        except FileNotFoundError:
            print(f"Error: Config file not found: {self.config_path}")
            sys.exit(1)
        except json.JSONDecodeError as e:
            print(f"Error: Invalid JSON in config file: {e}")
            sys.exit(1)

    def run_complete_demo(self, output_dir: str = None) -> Dict:
        """
        Run complete demonstration of all features
        
        Args:
            output_dir: Directory to save output files
            
        Returns:
            Dict containing all results
        """
        output_dir = Path(output_dir) if output_dir else Path("output")
        output_dir.mkdir(exist_ok=True)

        results = {
            "timestamp": datetime.now().isoformat(),
            "topological_sort": None,
            "priority_scheduling": None,
            "time_of_day_scheduling": None,
            "critical_service_handling": None,
            "summary": {}
        }

        print("\n" + "="*100)
        print("NETWORK SERVICE BOOT SEQUENCER & BANDWIDTH JOB SCHEDULER")
        print("="*100)

        # 1. Topological Sort for Service Dependencies
        print("\n[1/4] Running Topological Sort Analysis...")
        topo_result = self.analyze_service_dependencies()
        results["topological_sort"] = topo_result
        self._save_json(output_dir / "01_topological_sort.json", topo_result)

        # 2. Priority Scheduling without Aging (show starvation)
        print("\n[2/4] Running Priority Scheduling (No Aging - Shows Starvation)...")
        scheduler_no_aging = PreemptiveScheduler(self.jobs, enable_aging=False)
        results_no_aging = scheduler_no_aging.schedule()
        self._save_json(output_dir / "02a_scheduling_without_aging.json", results_no_aging)

        # 3. Priority Scheduling with Aging (fix starvation)
        print("        Running Priority Scheduling (With Aging - Prevents Starvation)...")
        scheduler_with_aging = PreemptiveScheduler(self.jobs, enable_aging=True)
        results_with_aging = scheduler_with_aging.schedule()
        self._save_json(output_dir / "02b_scheduling_with_aging.json", results_with_aging)

        # Combine scheduling results
        results["priority_scheduling"] = {
            "without_aging": results_no_aging,
            "with_aging": results_with_aging,
            "starvation_analysis": self._analyze_starvation(results_no_aging, results_with_aging)
        }

        # 4. Time-of-Day Scheduling (Bonus)
        print("\n[3/4] Running Time-of-Day Scheduling Analysis...")
        schedule_24h = TimeOfDayScheduler.generate_daily_schedule(self.jobs)
        results["time_of_day_scheduling"] = schedule_24h
        self._save_json(output_dir / "03_time_of_day_schedule.json", schedule_24h)

        # 5. Critical Service Failure Handling (Bonus)
        print("\n[4/4] Simulating Critical Service Failures...")
        critical_results = self.simulate_critical_failures(topo_result["boot_sequence"])
        results["critical_service_handling"] = critical_results
        self._save_json(output_dir / "04_critical_service_failures.json", critical_results)

        # Generate summary
        results["summary"] = self._generate_summary(results)
        self._save_json(output_dir / "summary.json", results["summary"])

        return results

    def analyze_service_dependencies(self) -> Dict:
        """Analyze service dependencies using topological sort"""
        analyzer = TopologicalSortAnalyzer(self.services)
        
        # Check for cycles
        has_cycle, cycle = analyzer.detect_cycle()
        
        if has_cycle:
            return {
                "success": False,
                "error": f"Circular dependency detected: {' → '.join(cycle)}",
                "cycle": cycle
            }

        # Get boot sequence
        result = analyzer.get_boot_sequence()
        
        # Add additional analysis
        result["dependency_levels"] = {
            service["name"]: analyzer.validate_dependency_level(service["name"])
            for service in self.services
        }
        
        result["critical_path"] = self._find_critical_path(analyzer)

        return result

    def _find_critical_path(self, analyzer: TopologicalSortAnalyzer) -> List[str]:
        """Find longest dependency chain (critical path)"""
        levels = {s["name"]: analyzer.validate_dependency_level(s["name"]) 
                 for s in self.services}
        max_level = max(levels.values()) if levels else 0
        
        # Find all services at max level
        critical_services = [name for name, level in levels.items() if level == max_level]
        return critical_services

    def _analyze_starvation(self, results_no_aging: Dict, 
                          results_with_aging: Dict) -> Dict:
        """Compare starvation impact with and without aging"""
        analysis = {
            "scenario": "Low-Priority Job Starvation Analysis",
            "jobs_analyzed": []
        }

        # Find low-priority jobs
        for job_no_aging in results_no_aging["job_details"]:
            job_id = job_no_aging["job_id"]
            job_with_aging = next((j for j in results_with_aging["job_details"] 
                                  if j["job_id"] == job_id), None)
            
            if job_no_aging["priority"] <= 3 and job_with_aging:
                wait_improvement = (job_no_aging["wait_time"] - 
                                   job_with_aging["wait_time"])
                
                analysis["jobs_analyzed"].append({
                    "job_id": job_id,
                    "priority": job_no_aging["priority"],
                    "wait_time_without_aging": job_no_aging["wait_time"],
                    "wait_time_with_aging": job_with_aging["wait_time"],
                    "improvement": wait_improvement,
                    "improvement_percent": (
                        (wait_improvement / job_no_aging["wait_time"] * 100)
                        if job_no_aging["wait_time"] > 0 else 0
                    ),
                    "preemptions_reduced": (
                        job_no_aging["preemptions"] - job_with_aging["preemptions"]
                    )
                })

        analysis["summary"] = {
            "avg_wait_improvement": round(
                sum(j["improvement"] for j in analysis["jobs_analyzed"]) / 
                len(analysis["jobs_analyzed"])
                if analysis["jobs_analyzed"] else 0, 2
            ),
            "total_preemptions_reduced": sum(
                j["preemptions_reduced"] for j in analysis["jobs_analyzed"]
            ),
            "conclusion": ("Aging effectively prevents starvation. Low-priority jobs "
                         "experience significant wait time improvements.")
        }

        return analysis

    def simulate_critical_failures(self, boot_sequence: List[Dict]) -> Dict:
        """Simulate various critical service failure scenarios"""
        boot_order = [s["name"] for s in boot_sequence]
        
        scenarios = {
            "scenario_1_dns_failure": {
                "description": "DNS Server fails during boot",
                "failed_services": ["DNS_SERVER"]
            },
            "scenario_2_critical_cascade": {
                "description": "Kernel fails - cascades to all services",
                "failed_services": ["KERNEL"]
            },
            "scenario_3_multiple_failures": {
                "description": "Multiple non-critical services fail",
                "failed_services": ["NTP_SERVICE", "LOGGING_SERVICE"]
            }
        }

        results = {}

        for scenario_id, scenario_config in scenarios.items():
            manager = CriticalServiceBootManager(self.services, boot_order)
            scenario_result = manager.simulate_boot(scenario_config["failed_services"])
            scenario_result["scenario_description"] = scenario_config["description"]
            scenario_result["failed_services"] = scenario_config["failed_services"]
            results[scenario_id] = scenario_result

        return results

    def _generate_summary(self, results: Dict) -> Dict:
        """Generate executive summary of all results"""
        topo = results["topological_sort"]
        sched = results["priority_scheduling"]
        tod = results["time_of_day_scheduling"]
        critical = results["critical_service_handling"]

        return {
            "topological_sort": {
                "services_analyzed": topo.get("total_services", 0),
                "boot_sequence_valid": topo.get("success", False),
                "critical_services": len(topo.get("critical_services", [])),
                "max_dependency_level": max(topo.get("dependency_levels", {}).values()) 
                                       if topo.get("dependency_levels") else 0,
                "errors": topo.get("error")
            },
            "priority_scheduling": {
                "total_jobs": len(self.jobs),
                "average_wait_time_without_aging": sched["without_aging"]["metrics"]["average_wait_time"],
                "average_wait_time_with_aging": sched["with_aging"]["metrics"]["average_wait_time"],
                "starvation_improvement": (
                    sched["without_aging"]["metrics"]["average_wait_time"] -
                    sched["with_aging"]["metrics"]["average_wait_time"]
                ),
                "total_preemptions": sched["with_aging"]["metrics"]["total_preemptions"]
            },
            "time_of_day": {
                "total_hours_scheduled": 24,
                "scheduling_policy": "Dynamic priority adjustment based on time period"
            },
            "critical_service_resilience": {
                "scenarios_tested": len(critical),
                "scenarios_with_failures": sum(
                    1 for scenario in critical.values() 
                    if not scenario.get("boot_successful", True)
                )
            }
        }

    @staticmethod
    def _save_json(filepath: Path, data: Dict):
        """Save results to JSON file"""
        filepath.parent.mkdir(exist_ok=True, parents=True)
        with open(filepath, 'w') as f:
            json.dump(data, f, indent=2)
        print(f"  ✓ Saved: {filepath.name}")

    def print_complete_report(self, results: Dict):
        """Print comprehensive text report"""
        print("\n\n" + "="*100)
        print("COMPLETE SYSTEM REPORT")
        print("="*100)

        # Topological Sort Report
        print("\n[1] TOPOLOGICAL SORT - SERVICE BOOT SEQUENCE")
        print("-"*100)
        topo = results["topological_sort"]
        
        if topo.get("success"):
            print(f"✓ Boot sequence valid for {topo['total_services']} services")
            print(f"✓ Critical services: {len(topo['critical_services'])}")
            print("\nBoot Order:")
            for entry in topo["boot_sequence"][:5]:
                critical = "[CRITICAL]" if entry["critical"] else ""
                deps = f"depends on: {', '.join(entry['dependencies'])}" if entry['dependencies'] else "no dependencies"
                print(f"  {entry['order']:2d}. {entry['name']:25s} {critical:15s} ({deps})")
            if len(topo["boot_sequence"]) > 5:
                print(f"  ... ({len(topo['boot_sequence'])-5} more services)")
        else:
            print(f"✗ Boot sequence FAILED: {topo['error']}")

        # Priority Scheduling Report
        print("\n[2] PRIORITY SCHEDULING - BANDWIDTH JOB SCHEDULING")
        print("-"*100)
        sched = results["priority_scheduling"]
        
        print("Without Aging (Shows Starvation):")
        print(f"  Average wait time: {sched['without_aging']['metrics']['average_wait_time']} time units")
        print(f"  Total preemptions: {sched['without_aging']['metrics']['total_preemptions']}")
        
        print("\nWith Aging (Prevents Starvation):")
        print(f"  Average wait time: {sched['with_aging']['metrics']['average_wait_time']} time units")
        print(f"  Total preemptions: {sched['with_aging']['metrics']['total_preemptions']}")
        
        analysis = sched["starvation_analysis"]
        if analysis["jobs_analyzed"]:
            print("\nStarvation Prevention (Low-Priority Jobs):")
            for job in analysis["jobs_analyzed"]:
                improvement = job["improvement_percent"]
                print(f"  {job['job_id']:20s}: {improvement:.1f}% wait time improvement")

        # Time-of-Day Report
        print("\n[3] TIME-OF-DAY SCHEDULING (BONUS)")
        print("-"*100)
        tod = results["time_of_day_scheduling"]
        print("24-hour scheduling policy applied")
        print(f"Time periods: NIGHT (8PM-6AM) | MORNING (6AM-9AM) | PEAK (9AM-5PM) | EVENING (5PM-8PM)")

        # Critical Service Failures Report
        print("\n[4] CRITICAL SERVICE FAILURE SCENARIOS (BONUS)")
        print("-"*100)
        critical = results["critical_service_handling"]
        for scenario_id, scenario in critical.items():
            status = "✓ OK" if scenario.get("boot_successful") else "✗ FAILURE"
            print(f"  {scenario_id}: {status}")
            print(f"    {scenario.get('scenario_description')}")
            print(f"    Services running: {scenario.get('services_running')}/{scenario.get('total_services')}")

        print("\n" + "="*100)


def main():
    """Main entry point"""
    # Determine config path
    config_path = Path(__file__).parent.parent / "config" / "services.json"
    
    if not config_path.exists():
        print(f"Error: Config file not found at {config_path}")
        sys.exit(1)

    # Create orchestrator
    orchestrator = NetworkServiceOrchestrator(str(config_path))

    # Run complete demo
    results = orchestrator.run_complete_demo(
        output_dir=Path(__file__).parent.parent / "output"
    )

    # Print comprehensive report
    orchestrator.print_complete_report(results)

    # Print detailed scheduling logs
    print("\n\n" + "="*100)
    print("DETAILED CONTEXT SWITCH LOG (WITH AGING)")
    print("="*100)
    scheduler = PreemptiveScheduler(orchestrator.jobs, enable_aging=True)
    scheduler_results = scheduler.schedule()
    scheduler.print_context_switch_log()

    # Print time-of-day schedule sample
    schedule_24h = TimeOfDayScheduler.generate_daily_schedule(orchestrator.jobs)
    # Show sample hours
    print("\n\n" + "="*100)
    print("TIME-OF-DAY SCHEDULING SAMPLE (3 Time Periods)")
    print("="*100)
    for hour in [2, 8, 14]:  # Sample from each major period
        hour_data = schedule_24h["hourly_schedule"][hour]
        print(f"\n⏰ {hour_data['time']} [{hour_data['period']}]")
        for i, job in enumerate(hour_data["job_execution_order"][:3], 1):
            print(f"  {i}. {job['job_id']}: P{job['original_priority']}→{job['adjusted_priority']}")

    print("\n✓ All analysis complete. Results saved to 'output/' directory.")


if __name__ == "__main__":
    main()
