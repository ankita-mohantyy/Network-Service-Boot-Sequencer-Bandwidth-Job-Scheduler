"""
Topological Sort Module - DFS-based Decrease & Conquer
Handles service dependency graph analysis and cycle detection
"""

from enum import Enum
from typing import Dict, List, Set, Tuple, Optional
from collections import defaultdict


class NodeState(Enum):
    """States during DFS traversal for cycle detection"""
    UNVISITED = 0
    VISITING = 1
    VISITED = 2


class TopologicalSortAnalyzer:
    """Analyzes service dependency graphs using DFS-based topological sort"""

    def __init__(self, services: List[Dict]):
        """
        Initialize analyzer with services list
        
        Args:
            services: List of service dicts with 'name' and 'dependencies'
        """
        self.services = services
        self.graph = defaultdict(list)  # Adjacency list
        self.reverse_graph = defaultdict(list)  # Reverse adjacency list
        self.service_details = {}  # Store service metadata
        self._build_graph()

    def _build_graph(self):
        """Build adjacency list representation from service dependencies"""
        for service in self.services:
            name = service["name"]
            self.service_details[name] = service
            deps = service.get("dependencies", [])
            
            # Edge from each dependency to this service
            # (dependency must come before service)
            for dep in deps:
                self.graph[dep].append(name)
                self.reverse_graph[name].append(dep)
            
            # Ensure service is in graph even if no dependencies
            if name not in self.graph:
                self.graph[name] = []

    def detect_cycle(self) -> Tuple[bool, Optional[List[str]]]:
        """
        Detect cycles using DFS coloring
        
        Returns:
            (has_cycle: bool, cycle_path: Optional[List[str]])
        """
        state = {service["name"]: NodeState.UNVISITED for service in self.services}
        
        def dfs_cycle(node: str, path: List[str]) -> Optional[List[str]]:
            """DFS to detect cycle and return cycle path"""
            if state[node] == NodeState.VISITED:
                return None
            
            if state[node] == NodeState.VISITING:
                # Found cycle - extract it from path
                cycle_start_idx = path.index(node)
                return path[cycle_start_idx:] + [node]
            
            state[node] = NodeState.VISITING
            path.append(node)
            
            # Check all neighbors in reverse graph (predecessors)
            for neighbor in self.reverse_graph[node]:
                cycle = dfs_cycle(neighbor, path[:])
                if cycle:
                    return cycle
            
            state[node] = NodeState.VISITED
            return None

        # Try DFS from each unvisited node
        for service in self.services:
            name = service["name"]
            if state[name] == NodeState.UNVISITED:
                cycle = dfs_cycle(name, [])
                if cycle:
                    return True, cycle
        
        return False, None

    def topological_sort(self) -> Tuple[bool, List[str], Optional[str]]:
        """
        Perform topological sort using DFS (Decrease & Conquer)
        
        Returns:
            (success: bool, order: List[str], error_msg: Optional[str])
            If cycle detected, order is empty and error_msg contains cycle info
        """
        # First check for cycles
        has_cycle, cycle_path = self.detect_cycle()
        if has_cycle:
            cycle_str = " → ".join(cycle_path)
            error_msg = f"Circular dependency detected: {cycle_str}"
            return False, [], error_msg

        # DFS-based topological sort
        visited = set()
        stack = []

        def dfs(node: str):
            """DFS traversal for topological ordering"""
            visited.add(node)
            
            # Visit all dependencies first (reverse graph traversal)
            for neighbor in self.reverse_graph[node]:
                if neighbor not in visited:
                    dfs(neighbor)
            
            # Add to stack after visiting all dependencies
            stack.append(node)

        # Start DFS from all unvisited nodes
        for service in self.services:
            name = service["name"]
            if name not in visited:
                dfs(name)

        # Reverse stack to get topological order
        order = stack[::-1]
        return True, order, None

    def get_boot_sequence(self) -> Dict:
        """
        Generate complete boot sequence with dependency info
        
        Returns:
            Dict with boot order, critical services, and dependency info
        """
        success, order, error = self.topological_sort()
        
        result = {
            "success": success,
            "error": error,
            "boot_sequence": [],
            "total_services": len(self.services),
            "critical_services": []
        }

        if not success:
            return result

        # Build detailed boot sequence
        for idx, service_name in enumerate(order, 1):
            service = self.service_details[service_name]
            deps = service.get("dependencies", [])
            is_critical = service.get("critical", False)
            
            result["boot_sequence"].append({
                "order": idx,
                "name": service_name,
                "description": service.get("description", ""),
                "dependencies": deps,
                "critical": is_critical,
                "dependent_services": self.graph[service_name]
            })
            
            if is_critical:
                result["critical_services"].append(service_name)

        return result

    def get_startup_order(self) -> List[str]:
        """Get simple list of services in boot order"""
        success, order, _ = self.topological_sort()
        return order if success else []

    def validate_dependency_level(self, service_name: str) -> int:
        """
        Calculate depth level of service in dependency tree
        Level 0 = no dependencies
        
        Args:
            service_name: Name of service to analyze
            
        Returns:
            Maximum dependency depth
        """
        visited = set()

        def calc_depth(name: str) -> int:
            if name in visited:
                return 0
            visited.add(name)
            
            deps = self.reverse_graph[name]
            if not deps:
                return 0
            
            return 1 + max(calc_depth(dep) for dep in deps)

        return calc_depth(service_name)

    def print_dependency_tree(self, service_name: str = None, indent: int = 0):
        """Pretty print dependency tree"""
        if service_name is None:
            # Print all root nodes (no dependencies)
            roots = [s["name"] for s in self.services 
                    if not s.get("dependencies", [])]
            for root in roots:
                self.print_dependency_tree(root, 0)
            return

        prefix = "  " * indent
        service = self.service_details[service_name]
        critical_marker = "[CRITICAL]" if service.get("critical") else ""
        print(f"{prefix}├─ {service_name} {critical_marker}")
        print(f"{prefix}   └─ {service.get('description', '')}")
        
        for dependent in self.graph[service_name]:
            self.print_dependency_tree(dependent, indent + 1)
