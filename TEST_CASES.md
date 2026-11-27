# Test cases

74 automated test cases (`./run.sh test`). Result of the last run: see `outputs/traces/14_tests.txt` (all passing).

| ID | Module | Scenario | Category |
|---|---|---|---|
| TC01 | scheduler | fcfs known answer | Valid |
| TC02 | scheduler | sjf known answer | Valid |
| TC03 | scheduler | round robin known answer | Valid |
| TC04 | scheduler | srtf preempts | Valid |
| TC05 | scheduler | priority np order | Valid |
| TC06 | scheduler | priority preemptive | Valid |
| TC07 | scheduler | idle gap is recorded | Valid |
| TC08 | scheduler | single process boundary | Boundary |
| TC09 | scheduler | rr quantum larger than burst equals fcfs | Boundary |
| TC10 | scheduler | rr quantum one boundary | Boundary |
| TC11 | scheduler | invariants all algorithms | Valid |
| TC12 | scheduler | unknown algorithm | Invalid |
| TC13 | scheduler | bad quantum | Invalid |
| TC14 | scheduler | empty workload | Invalid |
| TC15 | scheduler | valid strings accepted | Valid |
| TC16 | scheduler | invalid inputs rejected | Invalid |
| TC17 | scheduler | too many processes | Valid |
| TC18 | memory | fifo known faults | Valid |
| TC19 | memory | lru known faults | Valid |
| TC20 | memory | optimal known faults | Valid |
| TC21 | memory | optimal is lower bound | Valid |
| TC22 | memory | belady anomaly for fifo | Valid |
| TC23 | memory | lru has no anomaly | Valid |
| TC24 | memory | single frame boundary | Boundary |
| TC25 | memory | frames ge distinct pages | Valid |
| TC26 | memory | hits plus faults | Valid |
| TC27 | memory | invalid page inputs | Invalid |
| TC28 | memory | unknown algorithm | Invalid |
| TC29 | memory | first fit | Valid |
| TC30 | memory | best fit places all | Valid |
| TC31 | memory | worst fit | Valid |
| TC32 | memory | external fragmentation detected | Valid |
| TC33 | memory | exact fit boundary | Boundary |
| TC34 | memory | nothing fits | Boundary |
| TC35 | memory | unknown strategy | Invalid |
| TC36 | deadlock_storage | safe sequence | Valid |
| TC37 | deadlock_storage | need matrix | Valid |
| TC38 | deadlock_storage | request granted | Valid |
| TC39 | deadlock_storage | request exceeds max | Valid |
| TC40 | deadlock_storage | request exceeds available | Valid |
| TC41 | deadlock_storage | request leads to unsafe state | Valid |
| TC42 | deadlock_storage | zero request boundary | Boundary |
| TC43 | deadlock_storage | state not mutated by requests | Valid |
| TC44 | deadlock_storage | unsafe initial state | Valid |
| TC45 | deadlock_storage | unknown process | Invalid |
| TC46 | deadlock_storage | malformed matrices | Invalid |
| TC47 | deadlock_storage | no deadlock | Valid |
| TC48 | deadlock_storage | deadlock found | Valid |
| TC49 | deadlock_storage | missing request matrix | Invalid |
| TC50 | deadlock_storage | fcfs | Valid |
| TC51 | deadlock_storage | sstf | Valid |
| TC52 | deadlock_storage | scan both directions | Valid |
| TC53 | deadlock_storage | cscan | Valid |
| TC54 | deadlock_storage | look and clook | Valid |
| TC55 | deadlock_storage | every request is serviced | Valid |
| TC56 | deadlock_storage | single request and head on request | Boundary |
| TC57 | deadlock_storage | duplicate requests | Boundary |
| TC58 | deadlock_storage | edge cylinders | Boundary |
| TC59 | deadlock_storage | invalid disk inputs | Invalid |
| TC60 | deadlock_storage | unknown algorithm | Invalid |
| TC61 | integration | valid run exit zero | Boundary |
| TC62 | integration | invalid data exit two no traceback | Invalid |
| TC63 | integration | missing file | Invalid |
| TC64 | integration | bad cli option values | Invalid |
| TC65 | integration | menu survives garbage then exits cleanly | Invalid |
| TC66 | integration | menu eof exits without crash | Boundary |
| TC67 | integration | load json errors | Invalid |
| TC68 | integration | load json ok | Valid |
| TC69 | integration | sysinfo json | Valid |
| TC70 | integration | sysinfo rejects bad argument | Invalid |
| TC71 | integration | missing script | Invalid |
| TC72 | integration | live processes become valid workload | Valid |
| TC73 | integration | run sh help and unknown | Invalid |
| TC74 | integration | full analysis generates outputs | Valid |

Category split: Boundary = 12, Invalid = 20, Valid = 42.

Expected values for the algorithm tests are the standard textbook results (Silberschatz *Operating System Concepts* examples), computed independently by hand.

Additional manual/scripted evidence: `outputs/traces/09_validation_errors.txt` (invalid inputs through the CLI) and `outputs/traces/10_menu_session.txt` (invalid entries typed into the interactive menu).
