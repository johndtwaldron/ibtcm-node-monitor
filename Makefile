.PHONY: test demo clean

test:
	PYTHONPATH=src python3 -m unittest discover -s tests -v

demo:
	rm -f build/evidence.jsonl
	PYTHONPATH=src python3 -m ibtcm.demo --output build/evidence.jsonl
	PYTHONPATH=src python3 -m ibtcm.report build/evidence.jsonl

clean:
	rm -rf build
