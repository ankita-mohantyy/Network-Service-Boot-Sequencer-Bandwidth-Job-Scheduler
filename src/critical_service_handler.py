"""
Critical Service Failure Handler (Bonus Feature)
Manages cascading failures when critical services fail during boot
"""

from typing import List, Dict, Set, Optional
from enum import Enum


class ServiceStatus(Enum):
    """Service execution status"""
    PENDING = "PENDING"
    BOOTING = "BOOTING"
    RUNNING = "RUNNING"
    FAILED = "FAILED"
    SKIPPED = "SKIPPED"


class CriticalServiceBootManager:
    """Manages service boot sequence with critical service failure handling"""

    def __init__(self, services: List[Dict], boot_order: List[str]):
        """
        Initialize boot manager
        
        Args:
            services: List of service dicts
            boot_order: Topological sort order for boot
        """
        self.services = services
        self.boot_order = boot_order
        self.service_map = {s["name"]: s for s in services}
        self.status = {s["name"]: ServiceStatus.PENDING for s in services}
        self.dependents = self._build_dependents_map()
        self.boot_log = []
        self.failures = []

    def _build_dependents_map(self) -> Dict[str, Set[str]]:
        """Build map of service -> services that depend on it"""
        dependents = {s["name"]: set() for s in self.services}
        
        for service in self.services:
            for dep in service.get("dependencies", []):
                dependents[dep].add(service["name"])
        
        return dependents

    def simulate_boot(self, failure_services: List[str] = None) -> Dict:
        """
        Simulate boot sequence with potential failures
        
        Args:
            failure_services: List of service names that will fail during boot
            
        Returns:
            Dict with boot results and cascading failure info
        """
        failure_services = failure_services or []
        self.boot_log = []
        self.failures = []

        for service_name in self.boot_order:
            service = self.service_map[service_name]
            is_critical = service.get("critical", False)

            # Check if this service is marked to fail
            if service_name in failure_services:
                self._handle_service_failure(service_name)
                continue

            # Check if dependencies failed
            deps = service.get("dependencies", [])
            failed_deps = [d for d in deps if self.status[d] == ServiceStatus.FAILED]
            skipped_deps = [d for d in deps if self.status[d] == ServiceStatus.SKIPPED]

            if failed_deps or skipped_deps:
                # This service must be skipped
                self.status[service_name] = ServiceStatus.SKIPPED
                reason = f"Depends on failed: {failed_deps}" if failed_deps else f"Depends on skipped: {skipped_deps}"
                
                self.boot_log.append({
                    "time": len(self.boot_log),
                    "service": service_name,
                    "status": "SKIPPED",
                    "reason": reason,
                    "critical": is_critical
                })

                # If this is critical, cascade the failure
                if is_critical:
                    self._cascade_skip(service_name)
            else:
                # Service boots successfully
                self.status[service_name] = ServiceStatus.RUNNING
                self.boot_log.append({
                    "time": len(self.boot_log),
                    "service": service_name,
                    "status": "RUNNING",
                    "reason": "All dependencies met",
                    "critical": is_critical
                })

        return self._generate_boot_report()

    def _handle_service_failure(self, service_name: str):
        """Handle failure of a service"""
        service = self.service_map[service_name]
        is_critical = service.get("critical", False)

        self.status[service_name] = ServiceStatus.FAILED
        self.failures.append({
            "service": service_name,
            "critical": is_critical,
            "description": service.get("description", "")
        })

        self.boot_log.append({
            "time": len(self.boot_log),
            "service": service_name,
            "status": "FAILED",
            "reason": "Service boot failure",
            "critical": is_critical
        })

        # Cascade: skip all dependent services if this is critical
        if is_critical:
            self._cascade_skip(service_name)

    def _cascade_skip(self, failed_service: str):
        """Recursively skip all services dependent on failed service"""
        to_skip = self.dependents[failed_service]
        
        for dependent in to_skip:
            if self.status[dependent] == ServiceStatus.PENDING:
                service = self.service_map[dependent]
                self.status[dependent] = ServiceStatus.SKIPPED
                
                self.boot_log.append({
                    "time": len(self.boot_log),
                    "service": dependent,
                    "status": "SKIPPED",
                    "reason": f"Cascading failure from {failed_service}",
                    "critical": service.get("critical", False)
                })
                
                # Recursively cascade
                self._cascade_skip(dependent)

    def _generate_boot_report(self) -> Dict:
        """Generate comprehensive boot report"""
        critical_failed = [s for s in self.failures if s["critical"]]
        critical_skipped = [b for b in self.boot_log 
                          if b["status"] == "SKIPPED" and b["critical"]]
        
        running_services = [b for b in self.boot_log if b["status"] == "RUNNING"]
        total_services = len(self.boot_order)
        
        return {
            "boot_successful": len(self.failures) == 0,
            "total_services": total_services,
            "services_running": len(running_services),
            "services_failed": len(self.failures),
            "services_skipped": total_services - len(running_services) - len(self.failures),
            "critical_failures": critical_failed,
            "critical_skipped": critical_skipped,
            "boot_log": self.boot_log,
            "running_services": [b["service"] for b in running_services],
            "impact_assessment": self._assess_impact()
        }

    def _assess_impact(self) -> Dict:
        """Assess impact of failures on system"""
        critical_services = [s["name"] for s in self.services if s.get("critical")]
        
        critical_running = [s for s in critical_services if self.status[s] == ServiceStatus.RUNNING]
        critical_failed = [s for s in critical_services if self.status[s] == ServiceStatus.FAILED]
        critical_skipped = [s for s in critical_services if self.status[s] == ServiceStatus.SKIPPED]

        system_healthy = len(critical_failed) == 0 and len(critical_skipped) == 0

        return {
            "system_healthy": system_healthy,
            "health_status": "HEALTHY" if system_healthy else "DEGRADED",
            "critical_services_running": len(critical_running),
            "critical_services_down": len(critical_failed) + len(critical_skipped),
            "essential_services": critical_running,
            "unavailable_services": critical_failed + critical_skipped,
            "recovery_recommendation": self._get_recovery_recommendation()
        }

    def _get_recovery_recommendation(self) -> str:
        """Generate recovery recommendation based on failures"""
        if not self.failures:
            return "System boot successful. All services operational."
        
        critical_failures = [f for f in self.failures if f["critical"]]
        if not critical_failures:
            return "Non-critical services failed. System operational with reduced features."
        
        failed_names = [f["service"] for f in critical_failures]
        return (f"CRITICAL FAILURE: {', '.join(failed_names)} must be recovered. "
               f"System is in DEGRADED state. Initiate manual recovery procedures.")

    def print_boot_sequence(self):
        """Pretty print boot sequence"""
        print("\n" + "="*100)
        print("SERVICE BOOT SEQUENCE")
        print("="*100)
        
        for entry in self.boot_log:
            status = entry["status"]
            critical_marker = "[CRITICAL]" if entry["critical"] else ""
            
            # Color-code status
            status_symbol = {
                "RUNNING": "✓",
                "FAILED": "✗",
                "SKIPPED": "⊘"
            }.get(status, "•")
            
            print(f"{status_symbol} {entry['service']:25s} | {status:8s} | {critical_marker:10s} | {entry['reason']}")
        
        print("="*100)

    def print_impact_assessment(self):
        """Pretty print impact assessment"""
        report = self._generate_boot_report()
        impact = report["impact_assessment"]

        print("\n" + "="*100)
        print("IMPACT ASSESSMENT")
        print("="*100)
        print(f"System Status: {impact['health_status']}")
        print(f"  Critical Services Running: {impact['critical_services_running']}")
        print(f"  Critical Services Down: {impact['critical_services_down']}")
        print()
        
        if impact['essential_services']:
            print("✓ Essential Services Available:")
            for service in impact['essential_services']:
                print(f"  • {service}")
        
        if impact['unavailable_services']:
            print("\n✗ Unavailable Services:")
            for service in impact['unavailable_services']:
                print(f"  • {service}")
        
        print(f"\nRecovery Recommendation:")
        print(f"  {impact['recovery_recommendation']}")
        print("="*100)
