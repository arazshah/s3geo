FROM quay.io/keycloak/keycloak:26.5.7 AS distribution
FROM eclipse-temurin:21-jre-jammy
COPY --from=distribution --chown=1000:0 /opt/keycloak /opt/keycloak
COPY --chown=1000:0 deploy/keycloak/s3geo-realm.json /opt/keycloak/data/import/s3geo-realm.json
USER 1000
WORKDIR /opt/keycloak
EXPOSE 8080 9000
ENTRYPOINT ["/opt/keycloak/bin/kc.sh"]
