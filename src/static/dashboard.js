// ============================================================================
// NETWORK SERVICE BOOT SEQUENCER - INTERACTIVE DASHBOARD
// ============================================================================

const API_BASE = 'http://localhost:5000/api';

// Chart instance tracking
let waitTimeChartInstance = null;
let turnaroundChartInstance = null;
let hourChartInstance = null;

// ============================================================================
// INITIALIZATION
// ============================================================================

document.addEventListener('DOMContentLoaded', async function() {
    console.log('Dashboard initialized');
    
    // Load initial stats
    await loadStats();
    
    // Setup navigation
    setupNavigation();
    
    // Setup checkbox listener for Enable Priority Aging
    const enableAgingCheckbox = document.getElementById('enable-aging');
    if (enableAgingCheckbox) {
        enableAgingCheckbox.addEventListener('change', runSchedulingComparison);
    }
    
    // Load initial data
    await analyzeDependencies();
    
    // Update time
    updateTime();
    setInterval(updateTime, 1000);
});

// ============================================================================
// NAVIGATION & TAB SWITCHING
// ============================================================================

function setupNavigation() {
    const navTabs = document.querySelectorAll('.nav-tab');
    navTabs.forEach(tab => {
        tab.addEventListener('click', function() {
            const tabName = this.getAttribute('data-tab');
            switchTab(tabName);
        });
    });
}

function switchTab(tabName) {
    // Hide all tabs
    document.querySelectorAll('.tab-content').forEach(tab => {
        tab.classList.remove('active');
    });
    
    // Remove active class from nav tabs
    document.querySelectorAll('.nav-tab').forEach(tab => {
        tab.classList.remove('active');
    });
    
    // Show selected tab
    document.getElementById(tabName + '-tab').classList.add('active');
    document.querySelector(`[data-tab="${tabName}"]`).classList.add('active');
    
    // Load data for tab
    if (tabName === 'scheduling') {
        runSchedulingComparison();
    } else if (tabName === 'time-of-day') {
        loadTimeOfDaySchedule();
    } else if (tabName === 'failures') {
        loadFailureScenarios();
    } else if (tabName === 'config') {
        loadSystemInfo();
    } else if (tabName === 'boot-sequence') {
        loadBootSequenceStats();
        checkCycles();
    }
}

// ============================================================================
// API CALLS
// ============================================================================

async function apiCall(endpoint, method = 'GET', data = null) {
    try {
        const options = {
            method: method,
            headers: {
                'Content-Type': 'application/json',
            }
        };
        
        if (data) {
            options.body = JSON.stringify(data);
        }
        
        const response = await fetch(API_BASE + endpoint, options);
        const result = await response.json();
        
        if (!result.success) {
            console.error('API Error:', result.error);
            return null;
        }
        
        return result;
    } catch (error) {
        console.error('API Call Error:', error);
        return null;
    }
}

// ============================================================================
// STATISTICS & OVERVIEW
// ============================================================================

async function loadStats() {
    const result = await apiCall('/stats');
    if (result) {
        document.getElementById('stat-services').textContent = result.data.services;
        document.getElementById('stat-critical').textContent = result.data.critical_services;
        document.getElementById('stat-jobs').textContent = result.data.bandwidth_jobs;
    }
}

async function loadSystemInfo() {
    const result = await apiCall('/stats');
    if (result) {
        const info = result.data;
        document.getElementById('system-info').innerHTML = `
            <p><strong>Services:</strong> ${info.services}</p>
            <p><strong>Critical Services:</strong> ${info.critical_services}</p>
            <p><strong>Bandwidth Jobs:</strong> ${info.bandwidth_jobs}</p>
            <p><strong>Timestamp:</strong> ${new Date(info.timestamp).toLocaleString()}</p>
        `;
    }
}

function updateTime() {
    const now = new Date();
    document.getElementById('footer-time').textContent = now.toLocaleString();
}

// ============================================================================
// TOPOLOGICAL SORT / BOOT SEQUENCE
// ============================================================================

async function analyzeDependencies() {
    updateStatus('topo-status', 'Analyzing dependencies...');
    
    const result = await apiCall('/topological-sort');
    if (result) {
        displayBootSequence(result.data);
        updateStatus('topo-status', '✅ Analysis complete - No circular dependencies detected');
    } else {
        updateStatus('topo-status', '❌ Analysis failed');
    }
    
    // Also load dependency graph
    await loadDependencyGraph();
}

async function loadDependencyGraph() {
    const result = await apiCall('/dependency-graph');
    if (result) {
        visualizeDependencyGraph(result.data.nodes, result.data.links);
    }
}

function displayBootSequence(data) {
    const tbody = document.getElementById('boot-table-body');
    tbody.innerHTML = '';
    
    const sequence = data.boot_sequence || [];
    
    sequence.forEach((service, index) => {
        const row = tbody.insertRow();
        row.innerHTML = `
            <td>${index + 1}</td>
            <td><strong>${service.name}</strong></td>
            <td>${(service.dependencies || []).join(', ') || 'None'}</td>
            <td>${service.critical ? '🔴 Yes' : '⚪ No'}</td>
            <td>${service.description || ''}</td>
        `;
    });
}

async function loadBootSequenceStats() {
    const result = await apiCall('/topological-sort');
    if (result) {
        const sequence = result.data.boot_sequence || [];
        
        // Calculate statistics
        const totalServices = sequence.length;
        const criticalServices = sequence.filter(s => s.critical).length;
        const maxDependencies = Math.max(...sequence.map(s => (s.dependencies || []).length), 0);
        const servicesWithNoDependencies = sequence.filter(s => !s.dependencies || s.dependencies.length === 0).length;
        
        // Display statistics
        document.getElementById('boot-stats').innerHTML = `
            <table class="stats-table">
                <tr>
                    <td><strong>Total Services:</strong></td>
                    <td>${totalServices}</td>
                </tr>
                <tr>
                    <td><strong>Critical Services:</strong></td>
                    <td>${criticalServices}</td>
                </tr>
                <tr>
                    <td><strong>Non-Critical Services:</strong></td>
                    <td>${totalServices - criticalServices}</td>
                </tr>
                <tr>
                    <td><strong>Services (No Dependencies):</strong></td>
                    <td>${servicesWithNoDependencies}</td>
                </tr>
                <tr>
                    <td><strong>Max Dependencies:</strong></td>
                    <td>${maxDependencies}</td>
                </tr>
            </table>
        `;
    } else {
        document.getElementById('boot-stats').innerHTML = '<p>Failed to load statistics</p>';
    }
}

async function checkCycles() {
    const result = await apiCall('/cycle-detection');
    if (result) {
        if (result.has_cycle) {
            // Format cycle path with better readability
            const cyclePath = result.cycle_path || [];
            const cycleServices = cyclePath.slice(0, -1); // Remove last duplicate
            const cycleVisualization = cycleServices.join(' → ') + ' → ' + (cyclePath[0] || '');
            
            // Create detailed cycle error message
            const cycleList = cycleServices.join(', ');
            const html = `
                <p class="error"><strong>⚠️ CIRCULAR DEPENDENCY DETECTED!</strong></p>
                <div style="background-color: #ffe6e6; padding: 15px; border-radius: 5px; border-left: 4px solid #cc0000; margin: 10px 0;">
                    <p><strong>Cycle Path:</strong></p>
                    <p style="font-family: monospace; background: #fff3f3; padding: 10px; border-radius: 3px; overflow-x: auto;">
                        ${cycleVisualization}
                    </p>
                    <p><strong>Services Involved:</strong> ${cycleList}</p>
                    <p><strong>Total Services in Cycle:</strong> ${cycleServices.length}</p>
                    <p style="color: #cc0000; margin-top: 10px;">
                        <strong>⚠️ ERROR:</strong> The service dependency graph contains a circular reference. 
                        These services depend on each other directly or indirectly, which makes it impossible to determine a valid boot order.
                    </p>
                    <p style="margin-top: 10px; font-size: 0.9em; color: #555;">
                        <strong>Resolution Required:</strong> Break the circular dependency by removing one of the dependency links in the cycle above.
                    </p>
                </div>
            `;
            document.getElementById('cycle-status').innerHTML = html;
        } else {
            document.getElementById('cycle-status').innerHTML = `
                <p class="success"><strong>✅ No cycles detected</strong></p>
                <p>Service dependency graph is valid (DAG - Directed Acyclic Graph)</p>
            `;
        }
    }
}

function visualizeDependencyGraph(nodes, links) {
    const container = document.getElementById('graph-container');
    container.innerHTML = ''; // Clear
    
    // Create simple SVG visualization
    const width = container.clientWidth;
    const height = 500;
    
    const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
    svg.setAttribute('width', width);
    svg.setAttribute('height', height);
    svg.setAttribute('style', 'background-color: #f5f5f5; border-radius: 6px;');
    
    // Draw links
    const linkGroup = document.createElementNS('http://www.w3.org/2000/svg', 'g');
    links.forEach(link => {
        const line = document.createElementNS('http://www.w3.org/2000/svg', 'line');
        const srcIdx = nodes.findIndex(n => n.id === link.source);
        const tgtIdx = nodes.findIndex(n => n.id === link.target);
        
        if (srcIdx >= 0 && tgtIdx >= 0) {
            const x1 = (srcIdx % 4) * (width / 4) + 50;
            const y1 = Math.floor(srcIdx / 4) * 100 + 50;
            const x2 = (tgtIdx % 4) * (width / 4) + 50;
            const y2 = Math.floor(tgtIdx / 4) * 100 + 50;
            
            line.setAttribute('x1', x1);
            line.setAttribute('y1', y1);
            line.setAttribute('x2', x2);
            line.setAttribute('y2', y2);
            line.setAttribute('stroke', '#999');
            line.setAttribute('stroke-width', '1');
            line.setAttribute('marker-end', 'url(#arrowhead)');
            
            linkGroup.appendChild(line);
        }
    });
    svg.appendChild(linkGroup);
    
    // Draw nodes
    const nodeGroup = document.createElementNS('http://www.w3.org/2000/svg', 'g');
    nodes.forEach((node, index) => {
        const x = (index % 4) * (width / 4) + 50;
        const y = Math.floor(index / 4) * 100 + 50;
        
        const circle = document.createElementNS('http://www.w3.org/2000/svg', 'circle');
        circle.setAttribute('cx', x);
        circle.setAttribute('cy', y);
        circle.setAttribute('r', '30');
        circle.setAttribute('fill', node.critical ? '#cc0000' : '#0066cc');
        circle.setAttribute('opacity', '0.8');
        circle.setAttribute('style', 'cursor: pointer; transition: all 0.2s;');
        circle.addEventListener('mouseover', (e) => {
            circle.setAttribute('opacity', '1');
            circle.setAttribute('r', '35');
            showTooltip(node.label, x, y);
        });
        circle.addEventListener('mouseout', () => {
            circle.setAttribute('opacity', '0.8');
            circle.setAttribute('r', '30');
            hideTooltip();
        });
        
        nodeGroup.appendChild(circle);
        
        const text = document.createElementNS('http://www.w3.org/2000/svg', 'text');
        text.setAttribute('x', x);
        text.setAttribute('y', y);
        text.setAttribute('text-anchor', 'middle');
        text.setAttribute('dy', '0.3em');
        text.setAttribute('fill', 'white');
        text.setAttribute('font-size', '10');
        text.setAttribute('font-weight', 'bold');
        text.textContent = node.id.substring(0, 8);
        
        nodeGroup.appendChild(text);
    });
    svg.appendChild(nodeGroup);
    
    // Add arrow marker
    const defs = document.createElementNS('http://www.w3.org/2000/svg', 'defs');
    const marker = document.createElementNS('http://www.w3.org/2000/svg', 'marker');
    marker.setAttribute('id', 'arrowhead');
    marker.setAttribute('markerWidth', '10');
    marker.setAttribute('markerHeight', '10');
    marker.setAttribute('refX', '9');
    marker.setAttribute('refY', '3');
    marker.setAttribute('orient', 'auto');
    const polygon = document.createElementNS('http://www.w3.org/2000/svg', 'polygon');
    polygon.setAttribute('points', '0 0, 10 3, 0 6');
    polygon.setAttribute('fill', '#999');
    marker.appendChild(polygon);
    defs.appendChild(marker);
    svg.appendChild(defs);
    
    container.appendChild(svg);
}

function showTooltip(text, x, y) {
    // Could be enhanced with actual tooltip
    console.log(`Hovering over: ${text}`);
}

function hideTooltip() {
    // Hide tooltip
}

// ============================================================================
// PRIORITY SCHEDULING
// ============================================================================

async function runSchedulingComparison() {
    updateStatus('sched-status', 'Running scheduling comparison...');
    
    const result = await apiCall('/scheduling-comparison');
    if (result) {
        const enableAging = document.getElementById('enable-aging').checked;
        displaySchedulingComparison(result.without_aging, result.with_aging, enableAging);
        updateStatus('sched-status', '✅ Scheduling complete');
    } else {
        updateStatus('sched-status', '❌ Scheduling failed');
    }
}

function displaySchedulingComparison(noAging, withAging, enableAging = true) {
    if (enableAging) {
        // Show both comparisons
        document.getElementById('sched-no-aging-stats').parentElement.style.display = 'block';
        document.getElementById('sched-with-aging-stats').parentElement.style.display = 'block';
        
        displayMetrics('sched-no-aging-stats', noAging);
        displayMetrics('sched-with-aging-stats', withAging);
        
        // Create comparison charts
        createWaitTimeChart(noAging, withAging);
        createTurnaroundChart(noAging, withAging);
        
        // Display context switches
        displayContextSwitches(withAging.context_switches);
        
        // Display job details
        displayJobDetails(withAging.job_details);
    } else {
        // Show only without aging - hide the entire card div
        document.getElementById('sched-no-aging-stats').parentElement.style.display = 'block';
        document.getElementById('sched-with-aging-stats').parentElement.style.display = 'none';
        
        displayMetrics('sched-no-aging-stats', noAging);
        
        // Create single chart for without aging only
        createSingleSchedulingChart(noAging);
        
        // Display context switches
        displayContextSwitches(noAging.context_switches);
        
        // Display job details
        displayJobDetails(noAging.job_details);
    }
}

function createSingleSchedulingChart(data) {
    const jobs = data.job_details || [];
    const jobIds = jobs.map(j => j.job_id);
    const waits = jobs.map(j => (j.start_time || 0));
    const turnarounds = jobs.map(j => (j.turnaround_time || 0));
    
    // Destroy existing charts
    if (waitTimeChartInstance) {
        waitTimeChartInstance.destroy();
    }
    if (turnaroundChartInstance) {
        turnaroundChartInstance.destroy();
    }
    
    const ctx1 = document.getElementById('waitTimeChart').getContext('2d');
    waitTimeChartInstance = new Chart(ctx1, {
        type: 'bar',
        data: {
            labels: jobIds,
            datasets: [{
                label: 'Wait Time (Without Aging)',
                data: waits,
                backgroundColor: 'rgba(204, 0, 0, 0.6)',
                borderColor: 'rgba(204, 0, 0, 1)',
                borderWidth: 1
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: true,
            scales: {
                y: { beginAtZero: true }
            }
        }
    });
    
    const ctx2 = document.getElementById('turnaroundChart').getContext('2d');
    turnaroundChartInstance = new Chart(ctx2, {
        type: 'bar',
        data: {
            labels: jobIds,
            datasets: [{
                label: 'Turnaround Time (Without Aging)',
                data: turnarounds,
                backgroundColor: 'rgba(204, 0, 0, 0.6)',
                borderColor: 'rgba(204, 0, 0, 1)',
                borderWidth: 1
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: true,
            scales: {
                y: { beginAtZero: true }
            }
        }
    });
}

function displayMetrics(elementId, data) {
    const metrics = data.metrics || data;
    const html = `
        <p><strong>Avg Wait Time:</strong> ${metrics.average_wait_time ? metrics.average_wait_time.toFixed(2) : 'N/A'} units</p>
        <p><strong>Avg Turnaround:</strong> ${metrics.average_turnaround_time ? metrics.average_turnaround_time.toFixed(2) : 'N/A'} units</p>
        <p><strong>Total Preemptions:</strong> ${metrics.total_preemptions || 0}</p>
        <p><strong>CPU Utilization:</strong> ${metrics.cpu_utilization || 'N/A'}</p>
    `;
    document.getElementById(elementId).innerHTML = html;
}

function createWaitTimeChart(noAging, withAging) {
    const noAgingJobs = noAging.job_details || [];
    const withAgingJobs = withAging.job_details || [];
    
    const jobIds = noAgingJobs.map(j => j.job_id);
    const noAgingWaits = noAgingJobs.map(j => (j.start_time || 0));
    const withAgingWaits = withAgingJobs.map(j => (j.start_time || 0));
    
    // Destroy existing chart if it exists
    if (waitTimeChartInstance) {
        waitTimeChartInstance.destroy();
    }
    
    const ctx = document.getElementById('waitTimeChart').getContext('2d');
    waitTimeChartInstance = new Chart(ctx, {
        type: 'bar',
        data: {
            labels: jobIds,
            datasets: [
                {
                    label: 'Without Aging',
                    data: noAgingWaits,
                    backgroundColor: 'rgba(204, 0, 0, 0.6)',
                    borderColor: 'rgba(204, 0, 0, 1)',
                    borderWidth: 1
                },
                {
                    label: 'With Aging',
                    data: withAgingWaits,
                    backgroundColor: 'rgba(0, 204, 68, 0.6)',
                    borderColor: 'rgba(0, 204, 68, 1)',
                    borderWidth: 1
                }
            ]
        },
        options: {
            responsive: true,
            plugins: {
                title: {
                    display: true,
                    text: 'Job Wait Times Comparison'
                }
            },
            scales: {
                y: {
                    beginAtZero: true,
                    title: {
                        display: true,
                        text: 'Wait Time (units)'
                    }
                }
            }
        }
    });
}

function createTurnaroundChart(noAging, withAging) {
    const noAgingJobs = noAging.job_details || [];
    const withAgingJobs = withAging.job_details || [];
    
    const jobIds = noAgingJobs.map(j => j.job_id);
    const noAgingTurnaround = noAgingJobs.map(j => (j.completion_time || 0));
    const withAgingTurnaround = withAgingJobs.map(j => (j.completion_time || 0));
    
    // Destroy existing chart if it exists
    if (turnaroundChartInstance) {
        turnaroundChartInstance.destroy();
    }
    
    const ctx = document.getElementById('turnaroundChart').getContext('2d');
    turnaroundChartInstance = new Chart(ctx, {
        type: 'bar',
        data: {
            labels: jobIds,
            datasets: [
                {
                    label: 'Without Aging',
                    data: noAgingTurnaround,
                    backgroundColor: 'rgba(204, 0, 0, 0.6)',
                    borderColor: 'rgba(204, 0, 0, 1)',
                    borderWidth: 1
                },
                {
                    label: 'With Aging',
                    data: withAgingTurnaround,
                    backgroundColor: 'rgba(0, 204, 68, 0.6)',
                    borderColor: 'rgba(0, 204, 68, 1)',
                    borderWidth: 1
                }
            ]
        },
        options: {
            responsive: true,
            plugins: {
                title: {
                    display: true,
                    text: 'Job Turnaround Times Comparison'
                }
            },
            scales: {
                y: {
                    beginAtZero: true,
                    title: {
                        display: true,
                        text: 'Turnaround Time (units)'
                    }
                }
            }
        }
    });
}

function displayContextSwitches(switches) {
    const tbody = document.getElementById('context-table-body');
    tbody.innerHTML = '';
    
    if (!switches || switches.length === 0) {
        const row = tbody.insertRow();
        row.innerHTML = '<td colspan="4">No context switches recorded</td>';
        return;
    }
    
    // Show only first 15 context switches
    const limited = switches.slice(0, 15);
    
    limited.forEach((cs, index) => {
        const row = tbody.insertRow();
        row.innerHTML = `
            <td>${cs.time || cs.timestamp || index}</td>
            <td>${cs.from_job || 'IDLE'}</td>
            <td>${cs.to_job || 'IDLE'}</td>
            <td>${cs.reason || 'Scheduling'}</td>
        `;
    });
    
    if (switches.length > 15) {
        const row = tbody.insertRow();
        row.innerHTML = `<td colspan="4">... and ${switches.length - 15} more context switches</td>`;
    }
}

function displayJobDetails(jobs) {
    const tbody = document.getElementById('job-details-body');
    tbody.innerHTML = '';
    
    if (!jobs || jobs.length === 0) {
        const row = tbody.insertRow();
        row.innerHTML = '<td colspan="6">No job details available</td>';
        return;
    }
    
    jobs.forEach(job => {
        const row = tbody.insertRow();
        const waitTime = (job.start_time || 0);
        const turnaroundTime = (job.completion_time || 0);
        const preemptions = job.preemptions || 0;
        
        row.innerHTML = `
            <td><strong>${job.job_id}</strong></td>
            <td>P${job.priority}</td>
            <td>${job.burst_time}</td>
            <td>${waitTime.toFixed(1)}</td>
            <td>${turnaroundTime.toFixed(1)}</td>
            <td>${preemptions}</td>
        `;
    });
}

// ============================================================================
// TIME-OF-DAY SCHEDULING
// ============================================================================

async function loadTimeOfDaySchedule() {
    const schedule = await apiCall('/time-of-day-schedule');
    if (schedule) {
        createHourChart(schedule.data);
    }
    
    // Load initial hour (12:00)
    await updateHourSchedule(12);
}

function createHourChart(data) {
    const hourly = data.hourly_schedule || {};
    const hours = Object.keys(hourly).sort((a, b) => parseInt(a) - parseInt(b));
    
    if (hours.length === 0) return;
    
    // Prepare data for chart with priority breakdown
    const hourLabels = hours.map(h => {
        const period = parseInt(h) < 6 ? '🌙' : parseInt(h) < 12 ? '🌅' : parseInt(h) < 18 ? '☀️' : '🌆';
        return `${h.padStart(2, '0')}:00 ${period}`;
    });
    
    const totalJobs = [];
    const priorityP1 = [];
    const priorityP2P3 = [];
    const priorityP4Plus = [];
    const jobCounts = [];
    
    let maxJobs = 0;
    
    hours.forEach(h => {
        const scheduleData = hourly[h];
        let schedule = [];
        
        // Handle both array and object formats
        if (Array.isArray(scheduleData)) {
            schedule = scheduleData;
        } else if (scheduleData && typeof scheduleData === 'object') {
            schedule = scheduleData.jobs || [];
        }
        
        const jobCount = schedule.length;
        jobCounts.push(jobCount);
        maxJobs = Math.max(maxJobs, jobCount);
        
        // Count by priority level
        let p1Count = 0, p2p3Count = 0, p4PlusCount = 0;
        
        schedule.forEach(job => {
            const priority = job.adjusted_priority || job.priority || 'P5';
            const priorityNum = parseInt(priority.substring(1));
            
            if (priorityNum === 1) p1Count++;
            else if (priorityNum <= 3) p2p3Count++;
            else p4PlusCount++;
        });
        
        priorityP1.push(p1Count);
        priorityP2P3.push(p2p3Count);
        priorityP4Plus.push(p4PlusCount);
        totalJobs.push(jobCount);
    });
    
    // Find peak hour
    const peakHour = jobCounts.indexOf(Math.max(...jobCounts));
    
    // Destroy existing chart if it exists
    if (hourChartInstance) {
        hourChartInstance.destroy();
    }
    
    const ctx = document.getElementById('hourChart');
    if (!ctx) return; // Canvas doesn't exist
    
    hourChartInstance = new Chart(ctx, {
        type: 'bar',
        data: {
            labels: hourLabels,
            datasets: [
                {
                    label: 'P1 (Critical)',
                    data: priorityP1,
                    backgroundColor: 'rgba(255, 0, 0, 0.8)',
                    borderColor: 'rgba(255, 0, 0, 1)',
                    borderWidth: 1
                },
                {
                    label: 'P2-P3 (High)',
                    data: priorityP2P3,
                    backgroundColor: 'rgba(255, 165, 0, 0.8)',
                    borderColor: 'rgba(255, 165, 0, 1)',
                    borderWidth: 1
                },
                {
                    label: 'P4+ (Normal/Low)',
                    data: priorityP4Plus,
                    backgroundColor: 'rgba(0, 150, 255, 0.8)',
                    borderColor: 'rgba(0, 150, 255, 1)',
                    borderWidth: 1
                }
            ]
        },
        options: {
            indexAxis: undefined,
            responsive: true,
            maintainAspectRatio: true,
            plugins: {
                title: {
                    display: true,
                    text: '24-Hour Job Activity - Breakdown by Priority Level',
                    font: { size: 14, weight: 'bold' }
                },
                legend: {
                    display: true,
                    position: 'top'
                },
                tooltip: {
                    callbacks: {
                        afterLabel: function(context) {
                            const hourIndex = context.dataIndex;
                            const total = totalJobs[hourIndex];
                            const percentage = maxJobs > 0 ? ((total / maxJobs) * 100).toFixed(1) : 0;
                            const isPeak = hourIndex === peakHour ? ' 🔥 PEAK HOUR' : '';
                            return `Total: ${total} jobs (${percentage}% of peak)${isPeak}`;
                        }
                    }
                }
            },
            scales: {
                x: {
                    stacked: true,
                    title: {
                        display: true,
                        text: 'Hour of Day'
                    }
                },
                y: {
                    stacked: true,
                    beginAtZero: true,
                    title: {
                        display: true,
                        text: 'Number of Jobs'
                    }
                }
            }
        }
    });
}

async function updateHourSchedule(hour) {
    const hourNum = parseInt(hour);
    
    // Update display
    const startHour = `${hourNum.toString().padStart(2, '0')}:00`;
    const endHour = `${((hourNum + 1) % 24).toString().padStart(2, '0')}:00`;
    document.getElementById('hour-display').textContent = `${startHour} - ${endHour}`;
    
    // Get schedule for this hour
    const result = await apiCall(`/hour-schedule/${hourNum}`);
    if (result) {
        displayHourSchedule(result);
    }
}

function displayHourSchedule(result) {
    // Display period info
    const periodMap = {
        'NIGHT': '🌙 Night (8 PM - 6 AM): Low user demand, backups prioritized',
        'MORNING': '🌅 Morning (6 AM - 9 AM): Preparing for peak, critical patches',
        'PEAK': '⚡ Peak (9 AM - 5 PM): Maximum user demand, emergency patches',
        'EVENING': '🌆 Evening (5 PM - 8 PM): Transition to night, backups ramping up'
    };
    
    document.getElementById('period-info').innerHTML = `
        <p><strong>${result.time_period}:</strong></p>
        <p>${periodMap[result.time_period] || 'Unknown period'}</p>
    `;
    
    // Display jobs
    const tbody = document.getElementById('hour-jobs-body');
    tbody.innerHTML = '';
    
    result.jobs.forEach((job, index) => {
        const originalPri = job.original_priority;
        const adjustedPri = job.priority;
        const diff = originalPri - adjustedPri;
        const diffStr = diff > 0 ? `↑ +${diff}` : diff < 0 ? `↓ ${diff}` : '→';
        
        const row = tbody.insertRow();
        row.innerHTML = `
            <td>${index + 1}</td>
            <td><strong>${job.job_id}</strong></td>
            <td>${originalPri}</td>
            <td><strong>${adjustedPri}</strong> ${diffStr}</td>
            <td>${job.adjustment_reason || 'Time-based adjustment'}</td>
        `;
    });
}

// ============================================================================
// CRITICAL SERVICE FAILURES
// ============================================================================

async function loadFailureScenarios() {
    const result = await apiCall('/critical-failures');
    if (result) {
        displayFailureScenarios(result.data);
    }
    
    // Load custom failure services
    loadCustomFailureServices();
    
    // Load normal boot sequence in boot log
    loadNormalBootLog();
}

async function runFailureScenarios() {
    const result = await apiCall('/critical-failures');
    if (result) {
        displayFailureScenarios(result.data || result);
    }
}

function displayFailureScenarios(scenarios) {
    // Map scenario keys to element IDs
    const keyMap = {
        'scenario_1': '1',
        'scenario_2': '2', 
        'scenario_3': '3'
    };
    
    Object.keys(scenarios).forEach(scenarioKey => {
        const scenario = scenarios[scenarioKey];
        const numKey = keyMap[scenarioKey] || scenarioKey;
        const elementId = `scenario-${numKey}-result`;
        const element = document.getElementById(elementId);
        
        if (element && scenario) {
            const status = scenario.boot_successful ? '✅' : '❌';
            const html = `
                <p class="${scenario.boot_successful ? 'success' : 'error'}">
                    <strong>${status} ${scenario.scenario_description || 'Scenario'}</strong>
                </p>
                <p>Services running: ${scenario.services_running || 0}/${scenario.total_services || 0}</p>
                <p>Services failed: ${scenario.services_failed || 0}</p>
                ${scenario.critical_failures && scenario.critical_failures.length > 0 ? `
                    <p><strong>Critical Failures:</strong> ${scenario.critical_failures.map(s => s.service || s).join(', ')}</p>
                ` : ''}
                ${scenario.impact_assessment ? `
                    <p><strong>Status:</strong> ${scenario.impact_assessment.health_status}</p>
                    <p><strong>Recovery:</strong> ${scenario.impact_assessment.recovery_recommendation}</p>
                ` : ''}
            `;
            element.innerHTML = html;
        }
    });
}

async function loadCustomFailureServices() {
    const config = await apiCall('/config');
    if (config) {
        const container = document.getElementById('service-checkboxes');
        container.innerHTML = '';
        
        config.services.forEach(service => {
            const label = document.createElement('label');
            label.className = 'checkbox-label';
            label.innerHTML = `
                <input type="checkbox" value="${service.name}" class="service-fail-checkbox">
                ${service.name} ${service.critical ? '🔴' : '⚪'}
            `;
            container.appendChild(label);
        });
    }
}

async function simulateCustomFailure() {
    const checkboxes = document.querySelectorAll('.service-fail-checkbox:checked');
    const failedServices = Array.from(checkboxes).map(cb => cb.value);
    
    if (failedServices.length === 0) {
        alert('Please select at least one service to fail');
        return;
    }
    
    const result = await apiCall('/simulate-failure', 'POST', {
        failed_services: failedServices
    });
    
    if (result) {
        const html = `
            <p class="${result.data.boot_successful ? 'success' : 'error'}">
                <strong>${result.data.boot_successful ? '✅' : '❌'} Simulation Result</strong>
            </p>
            <p>Services running: ${result.data.services_running}/${result.data.total_services}</p>
            <p>Failed services: ${failedServices.join(', ')}</p>
            ${result.data.impact_assessment ? `
                <p><strong>Status:</strong> ${result.data.impact_assessment.health_status}</p>
            ` : ''}
        `;
        document.getElementById('custom-failure-result').innerHTML = html;
        
        // Update boot log with failure scenario
        updateBootLog(result.data, failedServices);
    }
}

function updateBootLog(simulationResult, failedServices) {
    const tbody = document.getElementById('boot-log-body');
    if (!tbody) return;
    
    tbody.innerHTML = '';
    
    const status = simulationResult.boot_successful ? 'RUNNING' : 'FAILED';
    const failedSet = new Set(failedServices);
    
    // Create boot log entries
    let step = 1;
    
    // Add header entry
    const headerRow = tbody.insertRow();
    headerRow.innerHTML = `
        <td>${step}</td>
        <td colspan="4"><strong>Custom Failure Simulation - ${failedServices.join(', ')}</strong></td>
    `;
    step++;
    
    // Add status entries for each failed service
    failedServices.forEach(service => {
        const row = tbody.insertRow();
        row.innerHTML = `
            <td>${step}</td>
            <td>${service}</td>
            <td>FAILED</td>
            <td>❌</td>
            <td>Custom failure simulation</td>
        `;
        step++;
    });
    
    // Add overall system status
    const statusRow = tbody.insertRow();
    statusRow.innerHTML = `
        <td>${step}</td>
        <td><strong>SYSTEM</strong></td>
        <td>${status}</td>
        <td>-</td>
        <td>${simulationResult.impact_assessment?.health_status || 'DEGRADED'}</td>
    `;
}

async function loadNormalBootLog() {
    const result = await apiCall('/topological-sort');
    if (result && result.data && result.data.boot_sequence) {
        const tbody = document.getElementById('boot-log-body');
        if (!tbody) return;
        
        tbody.innerHTML = '';
        
        let step = 1;
        
        // Add header entry
        const headerRow = tbody.insertRow();
        headerRow.innerHTML = `
            <td>${step}</td>
            <td colspan="4"><strong>Normal Boot Sequence - Topological Order</strong></td>
        `;
        step++;
        
        // Add each service in boot order
        result.data.boot_sequence.forEach(service => {
            const row = tbody.insertRow();
            const criticalIcon = service.critical ? '🔴' : '⚪';
            const status = 'RUNNING';
            row.innerHTML = `
                <td>${step}</td>
                <td>${service.name}</td>
                <td>${status}</td>
                <td>${criticalIcon}</td>
                <td>${service.description}</td>
            `;
            step++;
        });
        
        // Add overall system status
        const statusRow = tbody.insertRow();
        statusRow.innerHTML = `
            <td>${step}</td>
            <td><strong>SYSTEM</strong></td>
            <td>RUNNING</td>
            <td>-</td>
            <td>All services booted successfully</td>
        `;
    }
}

// ============================================================================
// CONFIGURATION
// ============================================================================

async function loadConfig() {
    const result = await apiCall('/config');
    if (result) {
        const config = {
            services: result.services,
            bandwidth_jobs: result.bandwidth_jobs
        };
        document.getElementById('config-editor').value = JSON.stringify(config, null, 2);
    }
}

async function saveConfig() {
    try {
        const configText = document.getElementById('config-editor').value;
        const config = JSON.parse(configText);
        
        const result = await apiCall('/config', 'POST', config);
        if (result) {
            alert('Configuration saved successfully!');
        }
    } catch (error) {
        alert('Invalid JSON: ' + error.message);
    }
}

async function exportReport(reportType) {
    const result = await apiCall(`/export/${reportType}`);
    if (result) {
        const dataStr = JSON.stringify(result.data, null, 2);
        const dataBlob = new Blob([dataStr], { type: 'application/json' });
        const url = URL.createObjectURL(dataBlob);
        const link = document.createElement('a');
        link.href = url;
        link.download = result.filename;
        link.click();
    }
}

// ============================================================================
// UTILITY FUNCTIONS
// ============================================================================

function updateStatus(elementId, message) {
    document.getElementById(elementId).innerHTML = `<p>${message}</p>`;
}

function showAlert(message, type = 'info') {
    const className = type === 'error' ? 'error' : type === 'success' ? 'success' : 'warning';
    alert(message); // Could be enhanced with better notification system
}
