ARG ARIADNE_SDK_IMAGE=ariadne-comfy-base:0.7.3b2-test
FROM ${ARIADNE_SDK_IMAGE}
ENV HOME=/run/ariadne-home \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    CUDA_VISIBLE_DEVICES="" \
    ARIADNE_KIT_EXPECTED_SDK=0.7.3b2
USER root
WORKDIR /opt/ariadne-comfy
COPY --chmod=0644 ariadne_local/*.py /opt/ariadne-comfy/prototype/ariadne_local/
COPY --chmod=0644 resident.py /opt/ariadne-comfy/prototype/resident.py
RUN chmod 0755 /opt/ariadne-comfy /opt/ariadne-comfy/prototype /opt/ariadne-comfy/prototype/ariadne_local
USER 10001:10001
ENTRYPOINT ["python", "-m", "prototype.resident"]
CMD []
