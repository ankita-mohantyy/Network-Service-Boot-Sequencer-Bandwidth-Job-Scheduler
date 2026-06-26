"""
Flask web application for interactive Network Service Boot Sequencer & Scheduler
Provides REST API and web dashboard for visualization and interaction
"""

from flask import Flask, render_template, jsonify, request, send_file
from flask_cors import CORS
import json
from pathlib import Path
from datetime import datetime
import io

from topological_sort import TopologicalSortAnalyzer
from priority_scheduler import PreemptiveScheduler
from time_of_day_scheduler import TimeOfDayScheduler
from critical_service_handler import CriticalServiceBootManager


app = Flask(__name__, 
            template_folder=str(Path(__file__).parent / 'templates'),
            static_folder=str(Path(__file__).parent / 'static'),
            static_url_path='/static')
CORS(app)

# Configuration paths
CONFIG_PATH = Path(__file__).parent.parent / "config" / "services.json"
OUTPUT_PATH = Path(__file__).parent.parent / "output"


def load_config():
    """Load configuration from JSON"""
    with open(CONFIG_PATH, 'r') as f:
        return json.load(f)


@app.route('/')
def index():
    """Serve main dashboard"""
    return render_template('dashboard.html')


# ============================================================================
# TOPOLOGICAL SORT API
# ============================================================================

@app.route('/api/topological-sort', methods=['GET'])
def get_topological_sort():
    """Analyze service dependencies and return boot sequence"""
    try:
        config = load_config()
        analyzer = TopologicalSortAnalyzer(config['services'])
        result = analyzer.get_boot_sequence()
        
        return jsonify({
            'success': True,
            'data': result
        })
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 400


@app.route('/api/cycle-detection', methods=['GET'])
def check_cycles():
    """Check for circular dependencies"""
    try:
        config = load_config()
        analyzer = TopologicalSortAnalyzer(config['services'])
        has_cycle, cycle = analyzer.detect_cycle()
        
        response = {
            'success': True,
            'has_cycle': has_cycle,
            'cycle_path': cycle if cycle else None
        }
        
        # Add additional details if cycle exists
        if has_cycle and cycle:
            response['cycle_details'] = {
                'services_in_cycle': cycle[:-1],  # Exclude the duplicate at the end
                'cycle_length': len(cycle) - 1,
                'description': f"Circular dependency detected involving {len(cycle) - 1} services"
            }
        
        return jsonify(response)
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 400


@app.route('/api/dependency-graph', methods=['GET'])
def get_dependency_graph():
    """Get service dependency graph for visualization"""
    try:
        config = load_config()
        analyzer = TopologicalSortAnalyzer(config['services'])
        
        # Build node and link data for visualization
        nodes = []
        links = []
        
        for service in config['services']:
            name = service['name']
            nodes.append({
                'id': name,
                'label': name,
                'critical': service.get('critical', False),
                'description': service.get('description', '')
            })
        
        for service in config['services']:
            for dep in service.get('dependencies', []):
                links.append({
                    'source': dep,
                    'target': service['name']
                })
        
        return jsonify({
            'success': True,
            'data': {
                'nodes': nodes,
                'links': links
            }
        })
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 400


# ============================================================================
# PRIORITY SCHEDULING API
# ============================================================================

@app.route('/api/scheduling', methods=['POST'])
def run_scheduling():
    """Run priority scheduling with or without aging"""
    try:
        config = load_config()
        enable_aging = request.json.get('enable_aging', True)
        
        scheduler = PreemptiveScheduler(config['bandwidth_jobs'], enable_aging=enable_aging)
        result = scheduler.schedule()
        
        return jsonify({
            'success': True,
            'data': result
        })
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 400


@app.route('/api/scheduling-comparison', methods=['GET'])
def compare_scheduling():
    """Compare scheduling with and without aging"""
    try:
        config = load_config()
        
        # Run both schedulers
        scheduler_no_aging = PreemptiveScheduler(config['bandwidth_jobs'], enable_aging=False)
        result_no_aging = scheduler_no_aging.schedule()
        
        scheduler_with_aging = PreemptiveScheduler(config['bandwidth_jobs'], enable_aging=True)
        result_with_aging = scheduler_with_aging.schedule()
        
        return jsonify({
            'success': True,
            'without_aging': result_no_aging,
            'with_aging': result_with_aging
        })
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 400


@app.route('/api/context-switches', methods=['POST'])
def get_context_switches():
    """Get context switch log for visualization"""
    try:
        config = load_config()
        enable_aging = request.json.get('enable_aging', True)
        
        scheduler = PreemptiveScheduler(config['bandwidth_jobs'], enable_aging=enable_aging)
        result = scheduler.schedule()
        
        # Extract just the context switches
        switches = result['context_switches']
        
        return jsonify({
            'success': True,
            'switches': switches,
            'total_switches': len(switches),
            'scheduling_type': result['scheduling_type']
        })
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 400


# ============================================================================
# TIME-OF-DAY SCHEDULING API
# ============================================================================

@app.route('/api/time-of-day-schedule', methods=['GET'])
def get_time_schedule():
    """Get 24-hour time-of-day schedule"""
    try:
        config = load_config()
        schedule = TimeOfDayScheduler.generate_daily_schedule(config['bandwidth_jobs'])
        
        return jsonify({
            'success': True,
            'data': schedule
        })
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 400


@app.route('/api/hour-schedule/<int:hour>', methods=['GET'])
def get_hour_schedule(hour):
    """Get priority adjustments for specific hour"""
    try:
        config = load_config()
        adjusted_jobs = TimeOfDayScheduler.apply_time_based_scheduling(config['bandwidth_jobs'], hour)
        
        time_period = TimeOfDayScheduler.get_time_period(hour)
        
        return jsonify({
            'success': True,
            'hour': hour,
            'time_period': time_period.value,
            'jobs': adjusted_jobs
        })
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 400


# ============================================================================
# CRITICAL SERVICE FAILURES API
# ============================================================================

@app.route('/api/critical-failures', methods=['GET'])
def get_critical_failures():
    """Simulate critical service failures"""
    try:
        config = load_config()
        analyzer = TopologicalSortAnalyzer(config['services'])
        _, boot_order, _ = analyzer.topological_sort()
        
        scenarios = {
            'scenario_1': {'description': 'DNS Server Failure', 'failed': ['DNS_SERVER']},
            'scenario_2': {'description': 'Kernel Failure (Root)', 'failed': ['KERNEL']},
            'scenario_3': {'description': 'Multiple Non-Critical', 'failed': ['NTP_SERVICE', 'LOGGING_SERVICE']}
        }
        
        results = {}
        for scenario_id, scenario in scenarios.items():
            manager = CriticalServiceBootManager(config['services'], boot_order)
            boot_result = manager.simulate_boot(scenario['failed'])
            boot_result['scenario_description'] = scenario['description']
            results[scenario_id] = boot_result
        
        return jsonify({
            'success': True,
            'data': results
        })
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 400


@app.route('/api/simulate-failure', methods=['POST'])
def simulate_failure():
    """Simulate custom failure scenario"""
    try:
        config = load_config()
        failed_services = request.json.get('failed_services', [])
        
        analyzer = TopologicalSortAnalyzer(config['services'])
        _, boot_order, _ = analyzer.topological_sort()
        
        manager = CriticalServiceBootManager(config['services'], boot_order)
        result = manager.simulate_boot(failed_services)
        
        return jsonify({
            'success': True,
            'data': result
        })
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 400


# ============================================================================
# CONFIGURATION API
# ============================================================================

@app.route('/api/config', methods=['GET'])
def get_config():
    """Get current configuration"""
    try:
        config = load_config()
        return jsonify({
            'success': True,
            'services': config['services'],
            'bandwidth_jobs': config['bandwidth_jobs']
        })
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 400


@app.route('/api/config', methods=['POST'])
def update_config():
    """Update configuration"""
    try:
        config = request.json
        
        # Validate
        if 'services' not in config or 'bandwidth_jobs' not in config:
            return jsonify({
                'success': False,
                'error': 'Invalid configuration format'
            }), 400
        
        # Save
        with open(CONFIG_PATH, 'w') as f:
            json.dump(config, f, indent=2)
        
        return jsonify({
            'success': True,
            'message': 'Configuration updated'
        })
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 400


# ============================================================================
# EXPORT API
# ============================================================================

@app.route('/api/export/<report_type>', methods=['GET'])
def export_report(report_type):
    """Export analysis results as JSON"""
    try:
        config = load_config()
        
        if report_type == 'topological-sort':
            analyzer = TopologicalSortAnalyzer(config['services'])
            data = analyzer.get_boot_sequence()
        elif report_type == 'scheduling':
            scheduler = PreemptiveScheduler(config['bandwidth_jobs'], enable_aging=True)
            data = scheduler.schedule()
        elif report_type == 'time-of-day':
            data = TimeOfDayScheduler.generate_daily_schedule(config['bandwidth_jobs'])
        else:
            return jsonify({'error': 'Unknown report type'}), 400
        
        # Create CSV download
        filename = f"{report_type}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        
        return jsonify({
            'success': True,
            'data': data,
            'filename': filename
        })
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 400


# ============================================================================
# STATUS & HEALTH
# ============================================================================

@app.route('/api/health', methods=['GET'])
def health():
    """Health check endpoint"""
    return jsonify({
        'status': 'healthy',
        'timestamp': datetime.now().isoformat()
    })


@app.route('/api/stats', methods=['GET'])
def get_stats():
    """Get system statistics"""
    try:
        config = load_config()
        
        stats = {
            'services': len(config['services']),
            'critical_services': sum(1 for s in config['services'] if s.get('critical', False)),
            'bandwidth_jobs': len(config['bandwidth_jobs']),
            'timestamp': datetime.now().isoformat()
        }
        
        return jsonify({
            'success': True,
            'data': stats
        })
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 400


if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)
