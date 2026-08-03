.PHONY: test demo serve lab clean

test:
	PYTHONPATH=src python3 -m unittest discover -s tests -v

demo:
	rm -f build/evidence.jsonl
	PYTHONPATH=src python3 -m ibtcm.demo --output build/evidence.jsonl
	PYTHONPATH=src python3 -m ibtcm.report build/evidence.jsonl

serve: demo
	PYTHONPATH=src python3 -m ibtcm.api

lab:
	PYTHONPATH=src python3 -m ibtcm.lab

clean:
	rm -rf build
