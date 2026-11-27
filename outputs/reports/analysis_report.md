# OSim analysis report (auto-generated)

## Observations

- Scheduling / Textbook mix: lowest average waiting time = SRTF (5.83), highest = RR(q=4) (12.50); best response = SRTF (3.17); most context switches = RR(q=4) (9).
- Scheduling / Convoy effect: lowest average waiting time = SRTF (8.11), highest = Priority-NP (50.89); best response = SRTF (5.33); most context switches = Priority-P (10).
- Scheduling / Random-20: lowest average waiting time = SRTF (27.40), highest = RR(q=4) (52.45); best response = SRTF (23.80); most context switches = RR(q=4) (40).
- Round Robin: raising the quantum from 1 to 10 cuts context switches from 130 to 24 but response time rises from 7.05 to 37.10.
- Memory / Textbook: with 4 frames, LRU has the fewest faults (8); LRU=8, FIFO=10, Clock=9, OPT=8.
- Memory / Uniform random: with 4 frames, OPT has the fewest faults (114); LRU=161, FIFO=159, Clock=159, OPT=114.
- Memory / High locality: with 4 frames, OPT has the fewest faults (43); LRU=68, FIFO=72, Clock=70, OPT=43.
- Belady's anomaly: FIFO faults go 9 -> 10 when frames increase 3 -> 4 (anomaly at frame counts [4]); LRU never increases ([12, 12, 10, 8, 5, 5, 5]).
- Allocation / Textbook: Best-fit placed the most processes (4/4) at 68.6% utilisation.
- Allocation / Larger mix: Best-fit placed the most processes (8/8) at 83.3% utilisation.
- Deadlock: initial state is SAFE (sequence P1, P3, P4, P0, P2); 1 of 4 sample requests were granted.
- Deadlock detection: No deadlock (P2 requests nothing) -> none; Deadlock (P2 requests one more C) -> DEADLOCK.
- Storage / Textbook: SSTF moves the head least (236); FCFS the most (640), i.e. 2.7x more.
- Storage / Random-50: SSTF moves the head least (295); FCFS the most (3101), i.e. 10.5x more.
- Storage / Clustered-50: SSTF moves the head least (249); FCFS the most (1250), i.e. 5.0x more.

## Charts

![disk_paths_textbook](../charts/disk_paths_textbook.png)
![disk_total_movement](../charts/disk_total_movement.png)
![mem_alloc_utilization](../charts/mem_alloc_utilization.png)
![mem_belady](../charts/mem_belady.png)
![mem_faults_high_locality](../charts/mem_faults_high_locality.png)
![mem_faults_textbook](../charts/mem_faults_textbook.png)
![mem_faults_uniform_random](../charts/mem_faults_uniform_random.png)
![sched_avg_response](../charts/sched_avg_response.png)
![sched_avg_turnaround](../charts/sched_avg_turnaround.png)
![sched_avg_waiting](../charts/sched_avg_waiting.png)
![sched_gantt_textbook](../charts/sched_gantt_textbook.png)
![sched_rr_quantum_switches](../charts/sched_rr_quantum_switches.png)
![sched_rr_quantum_time](../charts/sched_rr_quantum_time.png)
