package org.solidino.ledger;

import java.net.InetAddress;

import org.apache.catalina.core.StandardHost;

import org.springframework.boot.web.embedded.tomcat.TomcatServletWebServerFactory;
import org.springframework.boot.web.server.WebServerFactoryCustomizer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.env.Environment;
import org.springframework.http.MediaType;
import org.springframework.web.servlet.config.annotation.ContentNegotiationConfigurer;
import org.springframework.web.servlet.config.annotation.WebMvcConfigurer;

@Configuration
class LocalServerConfiguration implements WebMvcConfigurer {
    @Bean
    WebServerFactoryCustomizer<TomcatServletWebServerFactory> localServer(Environment env)
            throws java.net.UnknownHostException {
        String secret = env.getProperty("LEDGER_ADMIN_TOKEN", "");
        if (secret.codePointCount(0, secret.length()) < 16) {
            throw new IllegalStateException("A valid administrator credential is required");
        }
        String host = env.getRequiredProperty("server.address");
        InetAddress address = InetAddress.getByName(host);
        if (host.isBlank() || !address.isLoopbackAddress()) {
            throw new IllegalStateException("A loopback bind address is required");
        }
        return factory -> {
            factory.setAddress(address);
            // Connector-level rejections bypass Spring MVC; render them as sanitized JSON (IR-6, IR-7).
            factory.addContextCustomizers(context -> {
                if (context.getParent() instanceof StandardHost tomcatHost) {
                    tomcatHost.setErrorReportValveClass(LedgerErrorValve.class.getName());
                }
            });
        };
    }

    /** IR-6: every response is JSON whatever the client's Accept header asks for. */
    @Override
    public void configureContentNegotiation(ContentNegotiationConfigurer negotiation) {
        negotiation.ignoreAcceptHeader(true).defaultContentType(MediaType.APPLICATION_JSON);
    }
}
