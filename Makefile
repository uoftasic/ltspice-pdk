# Test entry points. See TESTING.md.
.PHONY: test test-quick test-ltspice ltspice-image

test:            ## fetch, reproduce, licenses, symbols and ngspice stages in the pinned image
	scripts/test-in-docker.sh

test-quick:      ## the same with a 6-case ngspice subset
	scripts/test-in-docker.sh --quick

test-ltspice:    ## optional: run the download ZIPs' examples in LTspice under Wine
	scripts/test-in-docker.sh --ltspice

ltspice-image:   ## build the local LTspice image (downloads LTspice from analog.com)
	docker build -t ltspice-pdk-ltspice:local docker/ltspice
