"""Unit tests for all manual Python Data Structures and Sorting Algorithms."""

import pytest

from data_structures.binary_search_tree import TransactionBST
from data_structures.hash_table import WalletHashTable
from data_structures.linked_list import TransactionLinkedList
from data_structures.priority_queue import TransactionPriorityQueue
from data_structures.queue import PendingTransactionQueue
from data_structures.sorting_algorithms import (
    bubble_sort,
    merge_sort,
    quick_sort,
    selection_sort,
)
from data_structures.stack import UndoOperationStack


def test_linked_list_operations():
    ll = TransactionLinkedList()
    ll.insert_at_head({"tx_ref": "TXN1", "amount_paise": 1000})
    ll.insert_at_tail({"tx_ref": "TXN2", "amount_paise": 2000})
    ll.insert_at_head({"tx_ref": "TXN0", "amount_paise": 500})

    assert len(ll) == 3
    assert [n["tx_ref"] for n in ll.traverse()] == ["TXN0", "TXN1", "TXN2"]

    found = ll.search("TXN1")
    assert found["found"] is True
    assert found["index"] == 1

    # Deletion denied by policy
    denied = ll.delete("TXN1", permit_fn=lambda tx: False)
    assert denied["deleted"] is False
    assert len(ll) == 3

    # Permitted deletion
    removed = ll.delete("TXN1", permit_fn=lambda tx: True)
    assert removed["deleted"] is True
    assert [n["tx_ref"] for n in ll.traverse()] == ["TXN0", "TXN2"]


def test_fifo_queue_operations():
    q = PendingTransactionQueue()
    q.enqueue({"tx_ref": "Q1", "amount_paise": 100})
    q.enqueue({"tx_ref": "Q2", "amount_paise": 200})
    q.enqueue({"tx_ref": "Q3", "amount_paise": 300})

    assert len(q) == 3
    assert q.peek()["tx_ref"] == "Q1"

    d1 = q.dequeue()
    d2 = q.dequeue()
    d3 = q.dequeue()
    d4 = q.dequeue()

    assert d1["data"]["tx_ref"] == "Q1"
    assert d2["data"]["tx_ref"] == "Q2"
    assert d3["data"]["tx_ref"] == "Q3"
    assert d4["dequeued"] is False
    assert q.is_empty() is True


def test_undo_stack_operations():
    stack = UndoOperationStack(max_capacity=2)
    assert stack.push({"tx_ref": "OP1", "eligible": False})["pushed"] is True
    assert stack.push({"tx_ref": "OP2", "eligible": True})["pushed"] is True
    # Overflow check
    assert stack.push({"tx_ref": "OP3", "eligible": True})["pushed"] is False

    popped = stack.pop_eligible(lambda op: (op["eligible"], "Ineligible"))
    assert popped["popped"] is True
    assert popped["data"]["tx_ref"] == "OP2"

    blocked = stack.pop_eligible(lambda op: (op["eligible"], "Ineligible"))
    assert blocked["popped"] is False
    assert blocked["reason"] == "Ineligible"


def test_hash_table_collision_handling():
    # Capacity 5 forces collisions across keys
    ht = WalletHashTable(capacity=5, auto_rehash=False)
    keys = [f"CFW10000{i}" for i in range(1, 10)]
    for idx, k in enumerate(keys):
        ht.insert(k, {"wallet_code": k, "idx": idx})

    assert len(ht) == 9
    assert ht.collisions >= 4

    for k in keys:
        res = ht.search(k)
        assert res["found"] is True
        assert res["value"]["wallet_code"] == k

    del_res = ht.delete("CFW100003")
    assert del_res["deleted"] is True
    assert ht.search("CFW100003")["found"] is False


def test_bst_insert_search_inorder_minmax_delete():
    bst = TransactionBST()
    amounts = [5000, 2000, 8000, 1000, 3500, 8000]
    for idx, amt in enumerate(amounts):
        bst.insert({"tx_ref": f"BST{idx}", "amount_paise": amt})

    assert bst.inorder_amounts() == [1000, 2000, 3500, 5000, 8000]
    assert bst.find_min()["amount_paise"] == 1000
    assert bst.find_max()["amount_paise"] == 8000

    found = bst.search(8000)
    assert found["found"] is True
    assert len(found["transactions"]) == 2

    assert bst.search(9999)["found"] is False

    del_res = bst.delete_amount(5000)
    assert del_res["deleted"] is True
    assert bst.inorder_amounts() == [1000, 2000, 3500, 8000]


def test_priority_queue_max_heap():
    pq = TransactionPriorityQueue()
    pq.insert({"tx_ref": "LOW"}, priority=2)
    pq.insert({"tx_ref": "HIGH"}, priority=9)
    pq.insert({"tx_ref": "MED"}, priority=5)
    pq.insert({"tx_ref": "URGENT"}, priority=10)

    order = []
    while not pq.is_empty():
        order.append(pq.extract_max()["data"]["tx_ref"])

    assert order == ["URGENT", "HIGH", "MED", "LOW"]


@pytest.mark.parametrize("sorter", [bubble_sort, selection_sort, merge_sort, quick_sort])
def test_sorting_algorithms(sorter):
    records = [
        {"tx_ref": "T1", "amount_paise": 4500, "created_at": "2026-12-04"},
        {"tx_ref": "T2", "amount_paise": 1200, "created_at": "2026-12-01"},
        {"tx_ref": "T3", "amount_paise": 9900, "created_at": "2026-12-03"},
        {"tx_ref": "T4", "amount_paise": 1200, "created_at": "2026-12-02"},
    ]

    asc, stats_asc = sorter(records, key="amount_paise", reverse=False)
    assert [r["amount_paise"] for r in asc] == [1200, 1200, 4500, 9900]
    assert stats_asc["comparisons"] > 0

    desc, _ = sorter(records, key="amount_paise", reverse=True)
    assert [r["amount_paise"] for r in desc] == [9900, 4500, 1200, 1200]

    by_date, _ = sorter(records, key="created_at", reverse=False)
    assert [r["created_at"] for r in by_date] == [
        "2026-12-01",
        "2026-12-02",
        "2026-12-03",
        "2026-12-04",
    ]
