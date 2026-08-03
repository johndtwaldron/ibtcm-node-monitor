.PHONY: test demo serve cobol lab clean

test:
	PYTHONPATH=src python3 -m unittest discover -s tests -v

demo:
	rm -f build/evidence.jsonl
	PYTHONPATH=src python3 -m ibtcm.demo --output build/evidence.jsonl
	PYTHONPATH=src python3 -m ibtcm.report build/evidence.jsonl

serve: demo
	PYTHONPATH=src python3 -m ibtcm.api

cobol:
	mkdir -p build/cobol
	cobc -x -free -Wall -o build/cobol/ibtcmctl mainframe/IBTCMCTL.cob

lab:
	PYTHONPATH=src python3 -m ibtcm.lab

clean:
	rm -rf build
