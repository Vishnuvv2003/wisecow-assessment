# Wisecow deployment and QA scripts

This project packages [nyrahul/wisecow](https://github.com/nyrahul/wisecow) for Docker and Kubernetes. The original Bash server is included as `wisecow.sh` under the upstream Apache 2.0 license. The container runs `app.py`, which keeps the original `fortune` and `cowsay` behavior and adds HTTP response handling, a health endpoint and TLS support. See [UPSTREAM.md](UPSTREAM.md) for the original instructions.

## 1. Build and run the image locally

Prerequisites are Docker, Python 3 and curl. On Windows, use WSL or Git Bash for the shell examples.

```bash
docker build -t wisecow:local .
docker run --rm -p 127.0.0.1:4499:4499 wisecow:local
```

In another terminal:

```bash
curl --fail http://localhost:4499/
python3 scripts/health_check.py http://localhost:4499/healthz
```

Docker reads the Dockerfile, installs the Debian packages that provide the commands, copies the server, and configures it to run as a non-root user. The port mapping forwards local TCP port 4499 to the container. The root endpoint asks `fortune` for text and passes that text to `cowsay` over standard input. The health endpoint responds without running either command. Stop the container with Ctrl+C.

## 2. Deploy to Kubernetes and verify TLS

Install kind, kubectl and OpenSSL alongside Docker. Run these commands from the repository root:

```bash
kind create cluster --name wisecow
kind load docker-image wisecow:local --name wisecow
kubectl create namespace wisecow

cert_dir=$(mktemp -d)
openssl req -x509 -newkey rsa:2048 -nodes -days 7 \
  -subj /CN=localhost -addext subjectAltName=DNS:localhost \
  -keyout "$cert_dir/tls.key" -out "$cert_dir/tls.crt"

kubectl -n wisecow create secret tls wisecow-tls \
  --cert="$cert_dir/tls.crt" --key="$cert_dir/tls.key"
kubectl -n wisecow apply -k k8s
kubectl -n wisecow rollout status deployment/wisecow --timeout=120s
kubectl -n wisecow get pods,svc
kubectl -n wisecow port-forward svc/wisecow 8443:443
```

In another terminal, replace `CERT_DIR` with the directory printed by `echo "$cert_dir"`:

```bash
curl --fail --cacert CERT_DIR/tls.crt https://localhost:8443/
python3 scripts/health_check.py --ca-file CERT_DIR/tls.crt https://localhost:8443/
```

1. kind runs a Kubernetes cluster in Docker. Loading the image puts it in the cluster's own image store.
2. OpenSSL creates a test certificate for `localhost`. The TLS Secret mounts the certificate and key into each pod. The Python server loads them at startup and negotiates TLS on port 4499. Keep the key outside the repository.
3. The Deployment maintains two replicas. HTTPS readiness probes determine which pods receive traffic. Liveness probes restart an unhealthy container. Kubernetes HTTPS probes check the response without verifying certificate trust. The external curl and Python checks validate the certificate and hostname.
4. The ClusterIP Service selects pods labeled `app: wisecow` and forwards port 443 to their named HTTPS port. Port forwarding lets a local client reach that internal Service without a load balancer.
5. Ctrl+C stops port forwarding. On a dedicated demo cluster, `kind delete cluster --name wisecow` deletes the demo resources. Delete the temporary certificate directory when done.

## 3. Build, publish and deploy with GitHub Actions

The [workflow](.github/workflows/ci-cd.yml) takes the following steps.

1. On pull requests and pushes to `main`, it builds the image and loads it into a temporary kind cluster. It provisions a test TLS certificate, applies the manifests, waits for the Deployment and verifies the cow output and HTTPS health check.
2. On `main`, it passes the tested image to the publish job. The job authenticates to GHCR with the repository's automatically issued `GITHUB_TOKEN` and pushes `ghcr.io/OWNER/REPOSITORY:COMMIT_SHA`. The image digest identifies the exact pushed content.
3. For an optional persistent cluster, it deploys that digest and waits for the rollout. A namespace-scoped GitHub environment and a concurrency group limit where and when deployment runs.

To enable the persistent deployment, provision a Kubernetes cluster reachable by GitHub-hosted runners. Create namespace `wisecow` and TLS Secret `wisecow-tls` there. Use a certificate for the hostname clients will use. The kubeconfig must authenticate noninteractively and have permission to read, create and patch the Deployment and Service and watch the Deployment in `wisecow`. In repository settings, create the `wisecow` environment, limit it to `main`, and add its `KUBE_CONFIG` secret with the kubeconfig contents. Set the repository Actions variable `ENABLE_CLUSTER_DEPLOY` to `true`. Leave this variable unset for the disposable-cluster demonstration.

A public GitHub repository and public GHCR package have independent visibility settings. A fresh GHCR package starts private. For a public demo image, change the package visibility from its package settings before deploying to a persistent cluster. A private package requires an image pull Secret attached to the pod's service account or configured on the pod. The Service stays internal by default. A persistent public endpoint requires a TCP load balancer or equivalent routing, matching DNS and a trusted certificate. Restart the Deployment after changing the mounted certificate so the processes reload it.

## 4. Run the two Python assessment scripts

### Application health checker

```bash
python3 scripts/health_check.py --timeout 3 http://localhost:4499/
python3 scripts/health_check.py --timeout 3 http://localhost:4499/missing
```

The checker makes a GET request without following redirects. A 2xx status prints `UP` and exits 0. Other status codes, connection errors, timeouts and TLS validation failures print `DOWN` and exit 1. Invalid arguments exit 2. Use `--ca-file` to trust the local test certificate. The script performs one check per invocation and can be scheduled for repeated checks.

### Log file analyzer

```bash
cat > /tmp/wisecow-access.log <<'LOG'
192.0.2.10 - - [02/Dec/2026:12:00:00 +0000] "GET / HTTP/1.1" 200 42
192.0.2.11 - - [02/Dec/2026:12:00:01 +0000] "GET /missing HTTP/1.1" 404 9
192.0.2.10 - - [02/Dec/2026:12:00:02 +0000] "GET /?source=demo HTTP/1.1" 200 42
LOG
python3 scripts/log_analyzer.py /tmp/wisecow-access.log --top 3
```

The analyzer reads Apache or Nginx common or combined-format access logs one line at a time. It counts valid requests, 404s, paths and client IPs. It groups query-string variants under the same path and reports malformed lines separately. The example produces three requests, one 404, and two requests each for `/` and for client `192.0.2.10`. An unreadable file exits 1.

## Demonstration order

Show the Docker response, the Kubernetes pods and Service, and the trusted HTTPS response. Then show the GitHub Actions run and published commit tag. Finish by showing the health checker detect a 404 and the analyzer count 404s in the example log.
