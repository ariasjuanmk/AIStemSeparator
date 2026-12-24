#pragma once
#include <juce_audio_utils/juce_audio_utils.h>
#include <functional>

/** Habla con el motor local (127.0.0.1:8791), que es el que separa con la placa de video. */
class Motor : private juce::Thread
{
public:
    struct Stem   { juce::String clave, nombre; };
    struct Familia{ juce::String titulo, color; juce::Array<Stem> stems; };

    struct Estado
    {
        bool conectado = false, arrancando = false, ocupado = false, tieneClave = false;
        juce::String placa, etapa, detalle, error, fase;
        juce::StringArray avisos;
        double avance = 0;
        int transcurrido = 0, trabajo = 0;
    };

    Motor();
    ~Motor() override;

    Estado estado() const;
    juce::Array<Familia> familias() const;
    juce::StringArray online() const;

    /** Archivos ya separados por esta instancia del plugin: clave -> ruta. */
    juce::StringPairArray archivos() const;
    void restaurarArchivos (const juce::StringPairArray&);

    void separar (const juce::File&, const juce::StringArray& stems, const juce::String& calidad);
    void cancelar();
    bool arrancar();                    // enciende el motor instalado
    bool abrirAplicacion();
    bool instalado() const;
    bool trabajando() const             { return enCurso; }

private:
    void run() override;
    void consultar();
    static juce::File lanzador();
    static juce::var pedir (const juce::String& ruta, const juce::StringPairArray& parametros = {},
                            const juce::MemoryBlock* cuerpo = nullptr, int* codigo = nullptr);

    juce::CriticalSection candado;
    Estado actual;
    juce::Array<Familia> catalogo;
    juce::StringArray soloOnline;
    juce::StringPairArray listos;
    juce::File entrada;
    juce::StringArray pedidos;
    juce::String calidadPedida;
    std::atomic<bool> hayPedido { false }, hayCancelacion { false }, enCurso { false };
    int miTrabajo = -1;
    juce::uint32 arranque = 0;
};
