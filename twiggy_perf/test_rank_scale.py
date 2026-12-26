"""Synthetic bounded ranking parity and concurrent isolation regressions."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
import itertools
import random
import unittest
from unittest.mock import patch
from twiggy_pareto import rank
from twiggy_graph.graph import Graph, graph_rank
from twiggy_pareto.test_pareto import row as pareto_row
from twiggy_graph.test_graph import row as graph_row
from twiggy_cache.bench import dataset
from .rank_reference import brute_frontier, eager_graph_rank


class FrontierTest(unittest.TestCase):
    def test_exhaustive_small_grid_subsets(self):
        grid=list(itertools.product(range(2),repeat=3))
        for mask in range(1<<len(grid)):
            vectors=[v for i,v in enumerate(grid) if mask & (1<<i)]
            self.assertEqual(rank.efficient_vectors(vectors),brute_frontier(vectors))

    def test_seeded_random_oracle(self):
        rng=random.Random(58)
        for _ in range(100):
            vectors=[(rng.randrange(20),rng.randrange(20),-rng.randrange(6)) for _ in range(rng.randrange(1,151))]
            self.assertEqual(rank.efficient_vectors(vectors),brute_frontier(vectors))

    def test_large_all_nondominated(self):
        vectors=[(i,1000-i,-4) for i in range(1000)]
        self.assertEqual(rank.efficient_vectors(vectors),set(vectors))

    def test_large_dominated_chain(self):
        vectors=[(i,i,0) for i in range(1000)]
        self.assertEqual(rank.efficient_vectors(vectors),{(0,0,0)})

    def test_ties_and_equal_rating_eta(self):
        values=[(1,2,-4),(1,2,-4),(1,2,-5),(2,2,-5),(0,3,-5),(0,3,-4)]
        self.assertEqual(rank.efficient_vectors(values),{(1,2,-5),(0,3,-5)})

    def test_full_report_unchanged(self):
        rng=random.Random(580)
        rows=[pareto_row(str(i),rng.randrange(1,100),rng.randrange(1,50),rng.randrange(1,6)) for i in range(1000)]
        for limit in (1,10,20):
            with patch.object(rank,"efficient_vectors",brute_frontier):
                baseline=rank.pareto(rows,limit)
            self.assertEqual(rank.pareto(rows[::-1],limit),baseline)

    def test_tied_ids_not_dropped_at_frontier(self):
        rows=[pareto_row(str(i),100,10,4) for i in range(30)]
        result=rank.pareto(rows,20)
        self.assertEqual((result["total"],result["dominated_total"],len(result["items"])),(30,0,20))

    def test_no_input_mutation(self):
        rows=[pareto_row("A",1,2,3),pareto_row("B",2,1,3)]
        before=deepcopy(rows)
        rank.pareto(rows)
        self.assertEqual(rows,before)


class GraphScaleTest(unittest.TestCase):
    def test_complete_graph_report_on_original_catalogue(self):
        for city,rows in dataset().items():
            for term in ("nashta","rice","snack","unknownfood"):
                for limit in (1,10):
                    with self.subTest(city=city,term=term,limit=limit):
                        self.assertEqual(graph_rank(rows,term,limit),eager_graph_rank(rows,term,limit))

    def test_explain_only_returned_results(self):
        rows=[graph_row(str(i),"Masala Dosa") for i in range(100)]
        calls=[]
        original=Graph.explain
        def observed(self,path):
            calls.append(path)
            return original(self,path)
        with patch.object(Graph,"explain",observed):
            out=graph_rank(rows,"masala dosa",3)
        self.assertEqual(out["total"],100)
        self.assertEqual(len(calls),6)
        self.assertEqual(out,eager_graph_rank(rows,"masala dosa",3))

    def test_concurrent_separate_rankings(self):
        rows=[graph_row("A","Dosa"),graph_row("B","Pizza")]
        jobs=[(rows[:1],"nashta"),(rows[1:],"pizza"),(rows[:1],"pizza")]*12
        baseline=[eager_graph_rank(r,t) for r,t in jobs]
        with ThreadPoolExecutor(max_workers=4) as pool:
            actual=list(pool.map(lambda job:graph_rank(*job),jobs))
        self.assertEqual(actual,baseline)
        self.assertEqual(Counter(v["total"] for v in actual),{1:24,0:12})

    def test_concurrent_pareto_isolation(self):
        jobs=[[pareto_row(str(i),i+1,100-i,4) for i in range(n)] for n in (10,20,30,40)]*8
        with patch.object(rank,"efficient_vectors",brute_frontier):
            expected=[rank.pareto(rows) for rows in jobs]
        with ThreadPoolExecutor(max_workers=4) as pool:
            actual=list(pool.map(rank.pareto,jobs))
        self.assertEqual(actual,expected)
