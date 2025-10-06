.PHONY: deploy deploy-livekit deploy-livekit-sip

deploy:
	AWS_SDK_LOAD_CONFIG=true AWS_PROFILE=stg ecspresso deploy --config deploy/staging/livekit-agents/ecspresso.yml
