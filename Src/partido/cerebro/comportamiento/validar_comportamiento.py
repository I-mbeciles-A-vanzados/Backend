import asyncio
import psutil
import sys

MEMORY_LIMIT_BYTES = 50 * 1024 * 1024  # 50 MB
TIME_OUT = 2

class ValidadorComportamiento:
    def __init__(self, codigo: str):
        self.codigo = codigo
        # Aca se guarda el resultado de la ejecucion final del codigo del usuario
        self.resultado = None

    async def validar_comportamiento(self):
        """Lanza el proceso hijo en segundo plano sin bloquear."""
        comando = [sys.executable, "-c", self.codigo]
        
        try:
            # Lanzamos el proceso de forma asíncrona nativa
            proceso = await asyncio.create_subprocess_exec(
                *comando,
                preexec_fn=ValidadorComportamiento._limit_memory,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            
            # Esperamos el resultado con un límite de tiempo (Timeout)
            # asyncio.wait_for se encarga de lanzar TimeoutError si se pasa del tiempo
            stdout, stderr = await asyncio.wait_for(proceso.communicate(), timeout=TIME_OUT)
            
            self.resultado = {
                "status": "success",
                "stdout": stdout.decode().strip(),
                "stderr": stderr.decode().strip()
            }

        except asyncio.TimeoutError:
            # Si excede el tiempo, matamos el proceso hijo inmediatamente
            try:
                proceso.kill()
                await proceso.wait()  # Limpiamos el proceso del sistema
            except ProcessLookupError:
                # el proceso podria ya haber muerto o terminado antes de que decidamos ejecutarlo
                # cuando se intenta matar un proceso que ya no existe, python lanza este error y nosotros
                # lo ignoramos pues nuestro objetivo ya se cumplio
                pass
            
            self.resultado = {
                "status": "timeout_error",
                "message": f"El proceso hijo excedió el límite de {TIME_OUT} segundos y fue destruido."
            }
            
        except Exception as e:
            self.resultado = {
                "status": "error",
                "message": f"El proceso falló (posible exceso de memoria): {str(e)}"
            }
            
        # Lanzamos la excepción que solicitaste para avisar al flujo principal que terminó
        raise Exception("PROCESO_FINALIZADO")

    @staticmethod
    def _limit_memory():
        """Pone los límites de memoria nativos si el S.O. lo permite."""
        p = psutil.Process()
        try:
            p.rlimit(psutil.RLIMIT_AS, (MEMORY_LIMIT_BYTES, MEMORY_LIMIT_BYTES))
        except AttributeError:
            pass
