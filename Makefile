.PHONY: test demo serve clean

test:
	PYTHONPATH=src python3 -m unittest discover -s tests -v

demo:
	rm -f build/evidence.jsonl
	PYTHONPATH=src python3 -m ibtcm.demo --output build/evidence.jsonl
	PYTHONPATH=src python3 -m ibtcm.report build/evidence.jsonl

serve: demo
	PYTHONPATH=src python3 -m ibtcm.api

clean:
	rm -rf build
