# CashFlow – Digital Wallet Transaction Management System

**Category:** College Data Structures (DS) Mini Project  
**Theme:** Modern Pastel Fintech Dashboard  
**Tech Stack:** Python, Flask, SQLite, HTML5, CSS3, JavaScript, Bootstrap 5, Chart.js, Pandas

---

## 1. Project Overview

**CashFlow** is a full-stack digital wallet simulation inspired by Google Pay, PhonePe, and Paytm. Every core feature in the application is backed by manually implemented Python data structures and sorting algorithms, paired with atomic SQLite transactions (storing monetary amounts in integer paise) and an interactive **DS Laboratory**.

---

## 2. Windows Installation & Execution Instructions

1. **Open the project in VS Code** (`c:\Users\sava6\Desktop\CashFlow`).
2. **Create and activate a virtual environment (optional if using global Python 3.12+):**
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```
3. **Install dependencies:**
   ```powershell
   pip install -r requirements.txt
   ```
4. **Initialize and seed sample data (also runs automatically on first launch):**
   ```powershell
   python -m database.seed
   ```
5. **Run the application:**
   ```powershell
   python app.py
   ```
6. Open your browser to `http://127.0.0.1:5000`.

---

## 3. Sample Demonstration Accounts

| Role | Username | Password | Wallet ID | Initial Seeded Balance |
| :--- | :--- | :--- | :--- | :--- |
| **User** | `aarav` | `password123` | `CFW100002` | ₹18,450.00 |
| **User** | `priya` | `password123` | `CFW100003` | ₹24,800.00 |
| **User** | `rohan` | `password123` | `CFW100004` | ₹6,200.00 |
| **User** | `sneha` | `password123` | `CFW100005` | ₹31,500.00 |
| **Admin** | `admin` | `admin123` | `CFW100001` | ₹50,000.00 |

---

## 4. Data Structures & Algorithms Implemented

| Module | Data Structure / Algorithm | Application Feature | Time Complexities |
| :--- | :--- | :--- | :--- |
| `data_structures/linked_list.py` | **Singly Linked List** | Chronological transaction ledger (`insert`, `delete`, `search`, `traverse`) | Insert Head: `O(1)`, Search/Delete: `O(n)` |
| `data_structures/queue.py` | **FIFO Queue (Linked)** | Pending transfers queue (`enqueue`, `dequeue`, FIFO dispatch) | Enqueue/Dequeue/Peek: `O(1)` |
| `data_structures/stack.py` | **LIFO Stack (Linked)** | Undo eligible operations via compensating reversals (`push`, `pop`) | Push/Pop/Peek: `O(1)` |
| `data_structures/hash_table.py` | **Hash Table (Separate Chaining)** | Fast recipient wallet ID & username lookup with collision chains | Avg Lookup/Insert: `O(1)`, Worst: `O(n)` |
| `data_structures/binary_search_tree.py` | **Binary Search Tree** | Transaction amount indexing, inorder sorting, min/max amount lookup | Avg Insert/Search: `O(log n)`, Inorder: `O(n)` |
| `data_structures/priority_queue.py` | **Max-Heap Priority Queue** | Priority-based pending transfer processing without `heapq` | Insert / Extract Max: `O(log n)` |
| `data_structures/sorting_algorithms.py` | **Bubble, Selection, Merge, Quick Sort** | Transaction history sorting & live DS Lab pass-by-pass comparison | Bubble/Selection: `O(n^2)`, Merge/Quick: `O(n log n)` |

---

## 5. Running Automated Tests

Run the full `pytest` suite covering all 7 data structures, sorting algorithms, wallet atomic transfers, queues, undo stack, CSV exports, and Flask routes:

```powershell
pytest -v
```
