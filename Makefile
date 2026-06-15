.PHONY: check examples clean

check:
	python3 -m py_compile audit_lite.py
	python3 audit_lite.py --target examples/healthy-workspace --out .tmp/healthy --fail-on-finding
	python3 audit_lite.py --target examples/messy-workspace --out .tmp/messy

examples:
	python3 audit_lite.py --target examples/healthy-workspace --out .tmp/healthy
	python3 audit_lite.py --target examples/messy-workspace --out .tmp/messy

clean:
	rm -rf .tmp __pycache__ .pytest_cache
